"""Semester enrolment: a student combines published groups into a timetable and confirms it at once.

Academic progression gates it. Level L is Student.current_level: the semester the student last studied
(in the dev data it is the one in progress, so its subjects are "pendiente" until the period closes).
A required subject of the program at level <= L is PENDING (counted as "lost") when the student neither passed it nor
is taking it now: `perdida` if they took it and failed, `sin_cursar` if they never took it (a gap in their history). Standing: no lost subject -> `promovido` (may enrol up to L+1); 1..NIVELACION_MAX_SUBJECTS
-> `nivelacion` (may also reach L+1 but must enrol every lost subject this cycle and pays an extra
credits x NIVELACION_PRICE_PER_CREDIT charge); more -> `repite` (up to L only, lost subjects first, no extra charge).
A student with no enrolments at all is `nuevo` (admitted, no history): level 1 only, and does not pick groups —
the university assigns them automatically (see `_auto_assign_sections`), once, the first time they enrol. From
their second semester on (any enrolment history at all) they choose their own groups normally. Passing grade is 3.0
(Enrollment.passed). Lost subjects with no published group this period cannot be required.
Prior history: a student whose first recorded semester (min StudentPeriodRecord.semester_level) is above 1 joined mid-program,
so required subjects below that level with no enrolment at all are CREDITED (neither lost nor pending); only a count is exposed.
Subjects they took and failed, or never took at/above that level, still count.

Confirmation is one transaction. The chosen groups are locked (SELECT … FOR
UPDATE, in a fixed order so two students never deadlock), seats are counted
again under the lock, and either every enrolment is written or none is.
Previous periods are never touched: history stays as it was.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from flask import current_app
from sqlalchemy import func, select

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden
from ..extensions import db
from ..models import (
    AcademicPeriod,
    CourseSection,
    Enrollment,
    Program,
    ProgramCurriculum,
    SectionMeeting,
    Student,
    StudentCharge,
    StudentPeriodRecord,
    Subject,
)
from .common import WEEKDAYS, audit, meeting_dict, notify, overlaps, professor_person, section_meetings

ENROLLABLE_STATUSES = {"activo", "aplazado"}


def _student(principal: Principal) -> Student:
    if not principal.scope.student_id:
        raise Forbidden("La matrícula es solo para estudiantes.")
    return db.session.get(Student, principal.scope.student_id)


def open_period(university_id: uuid.UUID) -> AcademicPeriod | None:
    return db.session.scalar(
        select(AcademicPeriod)
        .where(AcademicPeriod.university_id == university_id, AcademicPeriod.enrollment_open.is_(True))
        .order_by(AcademicPeriod.starts_on)
        .limit(1)
    )


def _passed_subject_ids(student_id: uuid.UUID) -> set[uuid.UUID]:
    return set(
        db.session.scalars(
            select(CourseSection.subject_id)
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .where(Enrollment.student_id == student_id, Enrollment.passed.is_(True))
        )
    )


def _credited_subject_ids(student: Student) -> set[uuid.UUID]:
    """Required subjects below the student's first recorded semester that they never took here: prior history, not offered again."""
    first = db.session.scalar(select(func.min(StudentPeriodRecord.semester_level)).where(StudentPeriodRecord.student_id == student.id))
    if not first:
        return set()
    taken = select(CourseSection.subject_id).join(Enrollment, Enrollment.section_id == CourseSection.id).where(Enrollment.student_id == student.id)
    return set(db.session.scalars(
        select(ProgramCurriculum.subject_id).where(
            ProgramCurriculum.program_id == student.program_id, ProgramCurriculum.is_required.is_(True),
            ProgramCurriculum.semester_level < first, ProgramCurriculum.subject_id.not_in(taken))))


def _in_progress_subject_ids(student_id: uuid.UUID, period_id: uuid.UUID) -> set[uuid.UUID]:
    """Subjects the student is taking right now in another period: they cannot be enrolled again yet."""
    return set(
        db.session.scalars(
            select(CourseSection.subject_id)
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .where(Enrollment.student_id == student_id, Enrollment.status == "inscrito", Enrollment.passed.is_(None),
                   CourseSection.period_id != period_id)
        )
    )


def _confirmed(student_id: uuid.UUID, period_id: uuid.UUID) -> list[CourseSection]:
    return list(
        db.session.scalars(
            select(CourseSection)
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .where(Enrollment.student_id == student_id, Enrollment.status == "inscrito", CourseSection.period_id == period_id)
        )
    )


def _seat_counts(section_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not section_ids:
        return {}
    return dict(
        db.session.execute(
            select(Enrollment.section_id, func.count())
            .where(Enrollment.section_id.in_(section_ids), Enrollment.status == "inscrito")
            .group_by(Enrollment.section_id)
        ).all()
    )


def _cop(amount: Decimal | int) -> str:
    return "$" + f"{int(amount):,}".replace(",", ".")


def _progression(student: Student, period: AcademicPeriod | None) -> dict:
    """Where the student stands: per-subject results, lost subjects, standing and the level they may enrol up to."""
    config = current_app.config
    attempts: dict[uuid.UUID, dict] = {}
    last_start = None
    last_code = None
    taken_any = False
    seen: set[uuid.UUID] = set()   # any enrolment at all, cancelled included
    for enrollment, section, p in db.session.execute(
        select(Enrollment, CourseSection, AcademicPeriod)
        .join(CourseSection, CourseSection.id == Enrollment.section_id)
        .join(AcademicPeriod, AcademicPeriod.id == CourseSection.period_id)
        .where(Enrollment.student_id == student.id)
    ):
        taken_any = True
        seen.add(section.subject_id)
        if enrollment.status == "cancelado":
            continue
        if last_start is None or p.starts_on > last_start:
            last_start, last_code = p.starts_on, p.code
        a = attempts.setdefault(section.subject_id, {"passed": False, "ongoing": False})
        if enrollment.passed:
            a["passed"] = True
        elif enrollment.passed is None:
            a["ongoing"] = True

    level = student.current_level
    curriculum = db.session.execute(
        select(Subject, ProgramCurriculum.semester_level, ProgramCurriculum.is_required)
        .join(ProgramCurriculum, ProgramCurriculum.subject_id == Subject.id)
        .where(ProgramCurriculum.program_id == student.program_id)
        .order_by(ProgramCurriculum.semester_level, Subject.name)
    ).all()
    levels = {s.id: (lvl, req) for s, lvl, req in curriculum}
    top = max((lvl for _, lvl, _ in curriculum), default=level)
    subjects: list[dict] = []
    lost: list[dict] = []
    credited = 0
    first_level = db.session.scalar(select(func.min(StudentPeriodRecord.semester_level)).where(StudentPeriodRecord.student_id == student.id))
    if taken_any:
        for subject, lvl, required in curriculum:
            a = attempts.get(subject.id)
            if lvl > level or (not required and a is None):
                continue
            if required and subject.id not in seen and first_level and lvl < first_level:
                credited += 1
                continue
            status = ("sin_cursar" if a is None else "aprobada" if a["passed"] else "pendiente" if a["ongoing"] else "perdida")
            row = {"id": str(subject.id), "code": subject.code, "name": subject.name, "credits": subject.credits,
                   "level": lvl, "required": required, "status": status,
                   "passed": True if status == "aprobada" else None if status in {"pendiente", "sin_cursar"} else False}
            subjects.append(row)
            if status in {"perdida", "sin_cursar"} and required:
                lost.append(row)
    max_lost = config["NIVELACION_MAX_SUBJECTS"]
    standing = "nuevo" if not taken_any else "promovido" if not lost else "nivelacion" if len(lost) <= max_lost else "repite"
    allowed = min(top, 1 if standing == "nuevo" else level if standing == "repite" else level + 1)
    offered: set[uuid.UUID] = set()
    if period:
        offered = set(db.session.scalars(
            select(CourseSection.subject_id).where(
                CourseSection.program_id == student.program_id, CourseSection.period_id == period.id, CourseSection.status == "publicado")))
    # What can actually be required: lost subjects that have a group this period (all of them while there is no open period).
    mandatory = [r for r in lost if not period or uuid.UUID(r["id"]) in offered]
    price = config["NIVELACION_PRICE_PER_CREDIT"]
    extra = sum(r["credits"] for r in mandatory) * price if standing == "nivelacion" else 0
    names = ", ".join(r["name"] for r in lost)
    message = {
        "nuevo": "Bienvenido: tu horario de primer semestre lo asigna la universidad automáticamente.",
        "promovido": f"Cumples los requisitos para pasar a nivel {level + 1}.",
        "nivelacion": f"Puedes avanzar a nivel {level + 1} con nivelación: debes cursar en este ciclo {names}.",
        "repite": f"Tienes {len(lost)} asignaturas obligatorias pendientes (máximo {max_lost} para nivelar): debes repetirlas antes de avanzar.",
    }[standing]
    return {"level": level, "nextLevel": level + 1, "allowedLevel": allowed, "standing": standing,
            "lastPeriod": {"code": last_code} if last_code else None, "subjects": subjects, "lost": lost, "credited": credited,
            "mandatory": mandatory, "maxNivelacion": max_lost, "pricePerCredit": price, "extraAmount": extra,
            "creditsLost": sum(r["credits"] for r in mandatory), "canAdvance": standing in {"promovido", "nivelacion"},
            "message": message, "levels": levels,
            "dueOn": (period.starts_on + timedelta(days=30)).isoformat() if period else None}


def standing(principal: Principal) -> dict:
    student = _student(principal)
    prog = _progression(student, open_period(student.university_id))
    return {k: v for k, v in prog.items() if k not in {"mandatory", "levels"}}


def _card(section: CourseSection, subject: Subject, level: int | None, meetings: list[SectionMeeting], taken: int) -> dict:
    return {
        "id": str(section.id),
        "subject": {"id": str(subject.id), "code": subject.code, "name": subject.name, "credits": subject.credits, "level": level},
        "groupCode": section.group_code,
        "professor": professor_person(section.professor_id),
        "modality": section.modality,
        "meetings": [meeting_dict(m) for m in meetings],
        "capacity": section.capacity,
        "seatsLeft": max(0, section.capacity - taken),
    }


def offer(principal: Principal) -> dict:
    student = _student(principal)
    program = db.session.get(Program, student.program_id)
    period = open_period(student.university_id)
    base = {
        "student": {"code": student.student_code, "level": student.current_level, "status": student.status},
        "program": {"id": str(program.id), "name": program.name},
    }
    if not period:
        return {**base, "open": False, "period": None, "subjects": [], "confirmed": []}
    confirmed = _confirmed(student.id, period.id)
    meetings = section_meetings(s.id for s in confirmed)
    confirmed_cards = [_card(s, s.subject, None, meetings[s.id], 0) for s in confirmed]
    period_info = {"id": str(period.id), "code": period.code, "startsOn": period.starts_on.isoformat()}
    if confirmed:
        return {**base, "open": True, "period": period_info, "subjects": [], "confirmed": confirmed_cards}
    if student.status not in ENROLLABLE_STATUSES:
        return {**base, "open": True, "period": period_info, "subjects": [], "confirmed": [],
                "blocked": f"Tu estado académico es «{student.status}»: no puedes matricular asignaturas este período."}

    prog = _progression(student, period)
    if prog["standing"] == "nuevo":
        # First enrolment ever: no picker. The student confirms and the university assigns the groups.
        return {**base, "open": True, "period": period_info, "subjects": [], "confirmed": [],
                "standing": "nuevo", "allowedLevel": prog["allowedLevel"], "autoAssigned": True}
    lost_ids = {r["id"] for r in prog["lost"]}
    passed = _passed_subject_ids(student.id) | _in_progress_subject_ids(student.id, period.id) | _credited_subject_ids(student)
    rows = db.session.execute(
        select(CourseSection, Subject, ProgramCurriculum.semester_level)
        .join(Subject, Subject.id == CourseSection.subject_id)
        .join(ProgramCurriculum, (ProgramCurriculum.subject_id == Subject.id) & (ProgramCurriculum.program_id == program.id))
        .where(
            CourseSection.program_id == program.id,
            CourseSection.period_id == period.id,
            CourseSection.status == "publicado",
            ProgramCurriculum.semester_level <= prog["allowedLevel"],
        )
        .order_by(ProgramCurriculum.semester_level, Subject.name, CourseSection.group_code)
    ).all()
    rows = [r for r in rows if r[1].id not in passed]
    taken = _seat_counts([r[0].id for r in rows])
    meetings = section_meetings(r[0].id for r in rows)
    by_subject: dict[uuid.UUID, dict] = {}
    for section, subject, level in rows:
        entry = by_subject.setdefault(
            subject.id,
            {"id": str(subject.id), "code": subject.code, "name": subject.name, "credits": subject.credits, "level": level,
             "required": prog["levels"][subject.id][1], "lost": str(subject.id) in lost_ids, "groups": []},
        )
        entry["groups"].append(_card(section, subject, level, meetings[section.id], int(taken.get(section.id, 0))))
    return {**base, "open": True, "period": period_info, "subjects": list(by_subject.values()), "confirmed": [],
            "standing": prog["standing"], "allowedLevel": prog["allowedLevel"]}


def _problems(student: Student, period: AcademicPeriod, sections: list[CourseSection], counts: dict[uuid.UUID, int],
              requested: list[uuid.UUID], prog: dict) -> list[str]:
    problems: list[str] = []
    for s in sections:
        level = prog["levels"].get(s.subject_id, (0, True))[0]
        if level > prog["allowedLevel"]:
            if prog["standing"] == "repite":
                problems.append(f"Estás en repetición: solo puedes matricular hasta el nivel {prog['allowedLevel']}; {s.subject.name} es de nivel {level}.")
            else:
                problems.append(f"{s.subject.name} es de nivel {level}: por ahora solo puedes matricular hasta el nivel {prog['allowedLevel']}.")
    chosen = {s.subject_id for s in sections}
    for r in prog["mandatory"]:
        if uuid.UUID(r["id"]) not in chosen:
            if prog["standing"] == "nivelacion":
                problems.append(f"Te falta matricular {r['name']}: la nivelación exige cursarla en este ciclo.")
            else:
                problems.append(f"Te falta matricular {r['name']}: estás en repetición y debes cursarla antes de avanzar.")
    found = {s.id for s in sections}
    if len(set(requested)) != len(requested):
        problems.append("Elegiste el mismo grupo más de una vez.")
    if any(sid not in found for sid in requested):
        problems.append("Uno de los grupos elegidos ya no está disponible.")
    passed = _passed_subject_ids(student.id) | _credited_subject_ids(student)
    in_progress = _in_progress_subject_ids(student.id, period.id)
    subjects: dict[uuid.UUID, list[CourseSection]] = defaultdict(list)
    for s in sections:
        subjects[s.subject_id].append(s)
        if s.period_id != period.id or s.program_id != student.program_id or s.status != "publicado":
            problems.append(f"El grupo {s.group_code} de {s.subject.name} no está ofertado para tu programa en {period.code}.")
        if s.subject_id in passed:
            problems.append(f"Ya aprobaste {s.subject.name}.")
        elif s.subject_id in in_progress:
            problems.append(f"Estás cursando {s.subject.name} en este momento.")
        if counts.get(s.id, 0) >= s.capacity:
            problems.append(f"El grupo {s.group_code} de {s.subject.name} ya no tiene cupos.")
    for subject_sections in subjects.values():
        if len(subject_sections) > 1:
            problems.append(f"Elegiste más de un grupo de {subject_sections[0].subject.name}; quédate con uno.")
    meetings = section_meetings(found)
    ordered = sorted(sections, key=lambda s: s.subject.name)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1 :]:
            for ma in meetings[a.id]:
                for mb in meetings[b.id]:
                    if ma.weekday == mb.weekday and overlaps(ma.starts_at, ma.ends_at, mb.starts_at, mb.ends_at):
                        problems.append(
                            f"{a.subject.name} ({a.group_code}) y {b.subject.name} ({b.group_code}) se cruzan el "
                            f"{WEEKDAYS[ma.weekday].lower()} de {max(ma.starts_at, mb.starts_at):%H:%M} a {min(ma.ends_at, mb.ends_at):%H:%M}."
                        )
    return list(dict.fromkeys(problems))


def _auto_assign_sections(student: Student, period: AcademicPeriod) -> list[CourseSection]:
    """Picks one section per required level-1 subject on the student's behalf: least-full seats first,
    skipping any choice that would clash with one already picked. Used only for a student's very first
    enrolment ("nuevo" standing, see module docstring); every semester after that they pick their own.
    """
    required_subject_ids = list(
        db.session.scalars(
            select(ProgramCurriculum.subject_id).where(
                ProgramCurriculum.program_id == student.program_id,
                ProgramCurriculum.semester_level == 1,
                ProgramCurriculum.is_required.is_(True),
            )
        )
    )
    if not required_subject_ids:
        return []
    # Lock every level-1 candidate up front, in a fixed order, same as the manual path locks its choices.
    candidates = list(
        db.session.scalars(
            select(CourseSection)
            .where(
                CourseSection.program_id == student.program_id,
                CourseSection.period_id == period.id,
                CourseSection.status == "publicado",
                CourseSection.subject_id.in_(required_subject_ids),
            )
            .order_by(CourseSection.id)
            .with_for_update()
        )
    )
    counts = _seat_counts([s.id for s in candidates])
    meetings = section_meetings(s.id for s in candidates)
    by_subject: dict[uuid.UUID, list[CourseSection]] = defaultdict(list)
    for s in candidates:
        by_subject[s.subject_id].append(s)
    chosen: list[CourseSection] = []
    chosen_meetings: list[SectionMeeting] = []
    for subject_id in required_subject_ids:
        options = sorted(
            (s for s in by_subject.get(subject_id, []) if counts.get(s.id, 0) < s.capacity),
            key=lambda s: (counts.get(s.id, 0), s.group_code),
        )
        for s in options:
            s_meetings = meetings[s.id]
            clashes = any(
                ma.weekday == mb.weekday and overlaps(ma.starts_at, ma.ends_at, mb.starts_at, mb.ends_at)
                for ma in s_meetings
                for mb in chosen_meetings
            )
            if clashes:
                continue
            chosen.append(s)
            chosen_meetings.extend(s_meetings)
            counts[s.id] = counts.get(s.id, 0) + 1
            break
    return chosen


def validate(principal: Principal, section_ids: list[uuid.UUID]) -> dict:
    student = _student(principal)
    period = open_period(student.university_id)
    if not period:
        raise ApiError("enrollment_closed", "La matrícula no está abierta en este momento.", 409)
    prog = _progression(student, period)
    if prog["standing"] == "nuevo":
        return {"valid": False, "problems": [], "standing": "nuevo", "extraAmount": 0, "autoAssigned": True}
    sections = list(db.session.scalars(select(CourseSection).where(CourseSection.id.in_(section_ids)))) if section_ids else []
    problems = _problems(student, period, sections, _seat_counts([s.id for s in sections]), section_ids, prog)
    return {"valid": not problems and bool(section_ids), "problems": problems, "standing": prog["standing"],
            "extraAmount": prog["extraAmount"]}


def confirm(principal: Principal, section_ids: list[uuid.UUID]) -> dict:
    student = _student(principal)
    period = open_period(student.university_id)
    if not period:
        raise ApiError("enrollment_closed", "La matrícula no está abierta en este momento.", 409)
    # One confirmation per student at a time.
    db.session.execute(select(Student.id).where(Student.id == student.id).with_for_update())
    if _confirmed(student.id, period.id):
        raise ApiError("already_enrolled", f"Ya confirmaste tu matrícula de {period.code}.", 409)
    if student.status not in ENROLLABLE_STATUSES:
        raise ApiError("not_enrollable", "Tu estado académico no permite matricular este período.", 409)
    prog = _progression(student, period)
    auto_assigned = prog["standing"] == "nuevo"
    if auto_assigned:
        # First enrolment ever: the university picks the level-1 groups, not the student.
        sections = _auto_assign_sections(student, period)
        if not sections:
            raise ApiError(
                "no_offer", "Todavía no hay oferta de primer nivel publicada para tu programa en este período.", 409
            )
    else:
        if not section_ids:
            raise ApiError("empty_selection", "Elige al menos un grupo para matricular.", 422)
        # Lock the chosen groups in a fixed order: concurrent students queue here instead of overbooking.
        sections = list(
            db.session.scalars(
                select(CourseSection).where(CourseSection.id.in_(section_ids)).order_by(CourseSection.id).with_for_update()
            )
        )
        counts = _seat_counts([s.id for s in sections])
        problems = _problems(student, period, sections, counts, section_ids, prog)
        if problems:
            raise ApiError("invalid_selection", "No se pudo matricular: revisa los conflictos.", 409, {"problems": problems})
    for s in sections:
        db.session.add(Enrollment(section_id=s.id, student_id=student.id, status="inscrito"))
    credits = sum(s.subject.credits for s in sections)
    extra = prog["extraAmount"]
    if extra and not db.session.scalar(select(StudentCharge.id).where(
            StudentCharge.student_id == student.id, StudentCharge.period_id == period.id, StudentCharge.concept == "nivelacion")):
        db.session.add(StudentCharge(student_id=student.id, period_id=period.id, concept="nivelacion", gross_amount=extra,
                                     discount_amount=0, net_amount=extra, due_on=period.starts_on + timedelta(days=30)))
    # Advancing happens once: this confirmation is the only one allowed per period.
    if prog["canAdvance"]:
        student.current_level = prog["allowedLevel"]
    record = db.session.scalar(
        select(StudentPeriodRecord).where(StudentPeriodRecord.student_id == student.id, StudentPeriodRecord.period_id == period.id)
    )
    if record:
        record.status = "activo"
        record.semester_level = student.current_level
        record.credits_attempted = credits
    else:
        db.session.add(
            StudentPeriodRecord(
                student_id=student.id,
                period_id=period.id,
                program_id=student.program_id,
                semester_level=student.current_level,
                is_new=prog["standing"] == "nuevo",
                status="activo",
                credits_attempted=credits,
            )
        )
    db.session.flush()
    audit(principal, "enrollment.confirmed", "student", student.id,
          {"period": period.code, "sections": [str(s.id) for s in sections], "credits": credits,
           "standing": prog["standing"], "extraAmount": int(extra), "autoAssigned": auto_assigned})
    body = f"{len(sections)} asignaturas, {credits} créditos."
    if auto_assigned:
        body = "La universidad asignó tu horario de primer semestre: " + body
    if extra:
        body += f" Nivelación: cargo adicional de {_cop(extra)}, vence el {period.starts_on + timedelta(days=30):%d/%m/%Y}."
    notify([principal.user.id], "matricula", f"Matrícula confirmada para {period.code}", body, "/estudiante/matricula")
    return {"period": period.code, "sections": len(sections), "credits": credits, "standing": prog["standing"],
            "extraAmount": int(extra), "level": student.current_level, "autoAssigned": auto_assigned}
