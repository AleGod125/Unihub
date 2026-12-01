"""Academic offer of a program: groups of pénsum subjects, their timetable and professor.

A subject (pénsum) is not a group: each period the director opens one or more
groups of it, gives each a professor, capacity and weekly timetable, and
publishes them. Published groups are what students combine at enrolment.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    CourseSection,
    Enrollment,
    Professor,
    Profile,
    Program,
    ProgramCurriculum,
    SectionMeeting,
    Subject,
    User,
)
from .common import (
    WEEKDAYS,
    audit,
    enrolled_count,
    meeting_dict,
    notify,
    overlaps,
    parse_time,
    professor_person,
    professor_user_id,
    section_meetings,
    student_user_ids,
)

GROUP_CODES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _program(principal: Principal, program_id: uuid.UUID) -> Program:
    program = db.session.get(Program, program_id)
    if not program or program.faculty.university_id != principal.user.university_id:
        raise NotFound("No existe ese programa.")
    if not principal.scope.manages_program_id(program.id, program.faculty_id):
        raise Forbidden("Ese programa está fuera de tu alcance.")
    return program


def _require_manager(principal: Principal, program: Program) -> None:
    """Writing the offer is for the program's director (and the rector, who oversees everything)."""
    if not principal.can("offer.manage") and not principal.scope.whole_university:
        raise Forbidden("Solo la dirección del programa puede modificar su oferta.")
    if not (principal.scope.whole_university or program.id in principal.scope.program_ids):
        raise Forbidden("Solo la dirección de este programa puede modificar su oferta.")


def _editable_period(period: AcademicPeriod) -> None:
    if period.ends_on < date.today():
        raise ApiError("period_closed", f"El período {period.code} ya terminó; su oferta es histórica.", 409)


def _validated_meetings(raw: list[dict]) -> list[dict]:
    if not raw:
        return []
    meetings = []
    for i, m in enumerate(raw, start=1):
        try:
            weekday = int(m.get("weekday"))
        except (TypeError, ValueError) as err:
            raise ApiError("invalid_meeting", f"Franja {i}: el día no es válido.", 422) from err
        if weekday not in WEEKDAYS:
            raise ApiError("invalid_meeting", f"Franja {i}: el día debe estar entre lunes y domingo.", 422)
        starts = parse_time(str(m.get("startsAt", "")), f"la franja {i}")
        ends = parse_time(str(m.get("endsAt", "")), f"la franja {i}")
        if ends <= starts:
            raise ApiError("invalid_meeting", f"Franja {i}: la hora de fin debe ser posterior a la de inicio.", 422)
        room = (m.get("room") or "").strip() or None
        meetings.append({"weekday": weekday, "starts_at": starts, "ends_at": ends, "room": room})
    for i, a in enumerate(meetings):
        for b in meetings[i + 1 :]:
            if a["weekday"] == b["weekday"] and overlaps(a["starts_at"], a["ends_at"], b["starts_at"], b["ends_at"]):
                raise ApiError("invalid_meeting", f"Dos franjas del mismo grupo se cruzan el {WEEKDAYS[a['weekday']].lower()}.", 422)
    return meetings


def find_conflicts(period_id: uuid.UUID, professor_id: uuid.UUID | None, meetings: list[dict],
                   exclude_section_id: uuid.UUID | None = None) -> list[str]:
    """A professor cannot teach two groups at once, and a room cannot host two groups at once."""
    if not meetings:
        return []
    rooms = {m["room"] for m in meetings if m["room"]}
    stmt = (
        select(SectionMeeting, CourseSection, Subject)
        .join(CourseSection, CourseSection.id == SectionMeeting.section_id)
        .join(Subject, Subject.id == CourseSection.subject_id)
        .where(CourseSection.period_id == period_id, CourseSection.status != "cerrado")
    )
    if exclude_section_id:
        stmt = stmt.where(CourseSection.id != exclude_section_id)
    conditions = []
    if professor_id:
        conditions.append(CourseSection.professor_id == professor_id)
    if rooms:
        conditions.append(SectionMeeting.room.in_(rooms))
    if not conditions:
        return []
    from sqlalchemy import or_

    problems: list[str] = []
    for other, section, subject in db.session.execute(stmt.where(or_(*conditions))):
        for m in meetings:
            if m["weekday"] != other.weekday or not overlaps(m["starts_at"], m["ends_at"], other.starts_at, other.ends_at):
                continue
            slot = f"{WEEKDAYS[m['weekday']].lower()} {other.starts_at:%H:%M}–{other.ends_at:%H:%M}"
            if professor_id and section.professor_id == professor_id:
                problems.append(f"El profesor ya dicta {subject.name} (grupo {section.group_code}) el {slot}.")
            if m["room"] and other.room == m["room"]:
                problems.append(f"El aula {m['room']} ya está ocupada por {subject.name} (grupo {section.group_code}) el {slot}.")
    return sorted(set(problems))


def _eligible_professor(program: Program, professor_id: uuid.UUID | None) -> Professor | None:
    if professor_id is None:
        return None
    professor = db.session.get(Professor, professor_id)
    if not professor or professor.university_id != program.faculty.university_id or not professor.is_active:
        raise ApiError("invalid_professor", "Selecciona un profesor activo de la universidad.", 422)
    if professor.faculty_id != program.faculty_id:
        raise ApiError("invalid_professor", "El profesor debe pertenecer a la facultad del programa.", 422)
    return professor


def section_summary(section: CourseSection, meetings: list[SectionMeeting] | None = None, enrolled: int | None = None) -> dict:
    subject = section.subject
    meetings = meetings if meetings is not None else list(section.meetings)
    enrolled = enrolled if enrolled is not None else enrolled_count(section.id)
    return {
        "id": str(section.id),
        "subject": {"id": str(subject.id), "code": subject.code, "name": subject.name, "credits": subject.credits},
        "groupCode": section.group_code,
        "capacity": section.capacity,
        "enrolled": enrolled,
        "seatsLeft": max(0, section.capacity - enrolled),
        "status": section.status,
        "modality": section.modality,
        "professor": professor_person(section.professor_id),
        "meetings": [meeting_dict(m) for m in meetings],
        "programId": str(section.program_id),
        "periodId": str(section.period_id),
    }


def program_offer(principal: Principal, program_id: uuid.UUID, period: AcademicPeriod) -> dict:
    program = _program(principal, program_id)
    sections = list(
        db.session.scalars(
            select(CourseSection)
            .where(CourseSection.program_id == program.id, CourseSection.period_id == period.id)
            .order_by(CourseSection.subject_id, CourseSection.group_code)
        )
    )
    counts = dict(
        db.session.execute(
            select(Enrollment.section_id, func.count())
            .where(Enrollment.section_id.in_([s.id for s in sections]), Enrollment.status == "inscrito")
            .group_by(Enrollment.section_id)
        ).all()
    ) if sections else {}
    meetings = section_meetings(s.id for s in sections)
    pensum = db.session.execute(
        select(ProgramCurriculum, Subject)
        .join(Subject, Subject.id == ProgramCurriculum.subject_id)
        .where(ProgramCurriculum.program_id == program.id)
        .order_by(ProgramCurriculum.semester_level, Subject.name)
    ).all()
    level_of = {entry.subject_id: entry.semester_level for entry, _ in pensum}
    rows = []
    for s in sections:
        summary = section_summary(s, meetings[s.id], int(counts.get(s.id, 0)))
        summary["level"] = level_of.get(s.subject_id)
        rows.append(summary)
    rows.sort(key=lambda r: (r["level"] or 99, r["subject"]["name"], r["groupCode"]))
    professors = db.session.execute(
        select(Professor, Profile, User)
        .join(Profile, Profile.id == Professor.profile_id)
        .outerjoin(User, User.profile_id == Profile.id)
        .where(Professor.faculty_id == program.faculty_id, Professor.is_active)
        .order_by(Profile.first_surname, Profile.given_names)
    ).all()
    return {
        "program": {"id": str(program.id), "name": program.name, "code": program.code},
        "period": {"id": str(period.id), "code": period.code, "enrollmentOpen": period.enrollment_open, "editable": period.ends_on >= date.today()},
        "canManage": principal.can("offer.manage") and (principal.scope.whole_university or program.id in principal.scope.program_ids),
        "sections": rows,
        "pensum": [
            {"subjectId": str(subj.id), "code": subj.code, "name": subj.name, "credits": subj.credits, "level": entry.semester_level}
            for entry, subj in pensum
        ],
        "professors": [
            {"id": str(p.id), "name": prof.full_name, "email": u.email if u else None, "degree": p.academic_degree}
            for p, prof, u in professors
        ],
    }


def create_section(principal: Principal, program_id: uuid.UUID, period: AcademicPeriod, *, subject_id: uuid.UUID,
                   capacity: int, professor_id: uuid.UUID | None, modality: str, meetings: list[dict]) -> CourseSection:
    program = _program(principal, program_id)
    _require_manager(principal, program)
    _editable_period(period)
    in_pensum = db.session.scalar(
        select(ProgramCurriculum).where(ProgramCurriculum.program_id == program.id, ProgramCurriculum.subject_id == subject_id)
    )
    if not in_pensum:
        raise ApiError("not_in_pensum", "Esa asignatura no hace parte del pénsum del programa.", 422)
    _eligible_professor(program, professor_id)
    clean = _validated_meetings(meetings)
    problems = find_conflicts(period.id, professor_id, clean)
    if problems:
        raise ApiError("schedule_conflict", "Hay choques de horario.", 409, {"conflicts": problems})
    taken = set(
        db.session.scalars(
            select(CourseSection.group_code).where(
                CourseSection.subject_id == subject_id, CourseSection.period_id == period.id, CourseSection.program_id == program.id
            )
        )
    )
    code = next((c for c in GROUP_CODES if c not in taken), None)
    if code is None:
        raise ApiError("too_many_groups", "Esta asignatura ya tiene el máximo de grupos para el período.", 409)
    section = CourseSection(
        subject_id=subject_id,
        period_id=period.id,
        program_id=program.id,
        professor_id=professor_id,
        group_code=code,
        capacity=capacity,
        status="borrador",
        modality=modality,
    )
    db.session.add(section)
    db.session.flush()
    for m in clean:
        db.session.add(SectionMeeting(section_id=section.id, **m))
    db.session.flush()
    audit(principal, "section.created", "course_section", section.id, {"group": code, "subjectId": str(subject_id)})
    return section


def update_section(principal: Principal, section_id: uuid.UUID, *, capacity: int | None, professor_id: uuid.UUID | None,
                   professor_set: bool, modality: str | None, meetings: list[dict] | None) -> CourseSection:
    section = db.session.get(CourseSection, section_id)
    if not section:
        raise NotFound("No existe ese grupo.")
    program = _program(principal, section.program_id)
    _require_manager(principal, program)
    period = db.session.get(AcademicPeriod, section.period_id)
    _editable_period(period)
    enrolled = enrolled_count(section.id)
    new_professor = professor_id if professor_set else section.professor_id
    if professor_set:
        _eligible_professor(program, professor_id)
    clean = _validated_meetings(meetings) if meetings is not None else [
        {"weekday": m.weekday, "starts_at": m.starts_at, "ends_at": m.ends_at, "room": m.room} for m in section.meetings
    ]
    problems = find_conflicts(period.id, new_professor, clean, exclude_section_id=section.id)
    if problems:
        raise ApiError("schedule_conflict", "Hay choques de horario.", 409, {"conflicts": problems})
    if capacity is not None:
        if capacity < enrolled:
            raise ApiError("capacity_below_enrolled", f"El grupo ya tiene {enrolled} estudiantes inscritos; el cupo no puede ser menor.", 409)
        section.capacity = capacity
    if modality is not None:
        section.modality = modality
    old_professor = section.professor_id
    section.professor_id = new_professor
    schedule_changed = False
    if meetings is not None:
        before = sorted((m.weekday, m.starts_at, m.ends_at, m.room) for m in section.meetings)
        after = sorted((m["weekday"], m["starts_at"], m["ends_at"], m["room"]) for m in clean)
        schedule_changed = before != after
        if schedule_changed:
            section.meetings.clear()
            db.session.flush()
            for m in clean:
                section.meetings.append(SectionMeeting(**m))
    db.session.flush()
    subject = section.subject
    if schedule_changed and enrolled and section.status == "publicado":
        notify(
            student_user_ids(section.id),
            "horario",
            f"Cambió el horario de {subject.name}",
            f"La dirección del programa modificó el horario del grupo {section.group_code}. Revisa tu horario.",
            "/estudiante",
        )
    if professor_set and new_professor != old_professor and new_professor:
        notify([professor_user_id(new_professor)], "asignacion", f"Te asignaron {subject.name}",
               f"Grupo {section.group_code}, período {period.code}.", "/docencia")
    audit(principal, "section.updated", "course_section", section.id,
          {"scheduleChanged": schedule_changed, "professorChanged": professor_set and new_professor != old_professor})
    return section


def publish_section(principal: Principal, section_id: uuid.UUID) -> CourseSection:
    section = db.session.get(CourseSection, section_id)
    if not section:
        raise NotFound("No existe ese grupo.")
    program = _program(principal, section.program_id)
    _require_manager(principal, program)
    period = db.session.get(AcademicPeriod, section.period_id)
    _editable_period(period)
    if section.status == "publicado":
        return section
    if not section.professor_id:
        raise ApiError("missing_professor", "Asigna un profesor antes de publicar el grupo.", 422)
    if not section.meetings:
        raise ApiError("missing_schedule", "Define al menos una franja horaria antes de publicar el grupo.", 422)
    problems = find_conflicts(
        period.id, section.professor_id,
        [{"weekday": m.weekday, "starts_at": m.starts_at, "ends_at": m.ends_at, "room": m.room} for m in section.meetings],
        exclude_section_id=section.id,
    )
    if problems:
        raise ApiError("schedule_conflict", "Hay choques de horario.", 409, {"conflicts": problems})
    section.status = "publicado"
    db.session.flush()
    notify([professor_user_id(section.professor_id)], "asignacion", f"Se publicó tu grupo de {section.subject.name}",
           f"Grupo {section.group_code}, período {period.code}.", "/docencia")
    audit(principal, "section.published", "course_section", section.id)
    return section


def delete_section(principal: Principal, section_id: uuid.UUID) -> None:
    section = db.session.get(CourseSection, section_id)
    if not section:
        raise NotFound("No existe ese grupo.")
    program = _program(principal, section.program_id)
    _require_manager(principal, program)
    if enrolled_count(section.id):
        raise ApiError("section_has_students", "El grupo tiene estudiantes inscritos; ciérralo en lugar de eliminarlo.", 409)
    if section.status != "borrador":
        raise ApiError("section_published", "Solo se eliminan grupos en borrador.", 409)
    audit(principal, "section.deleted", "course_section", section.id)
    db.session.delete(section)
    db.session.flush()
