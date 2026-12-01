"""A professor's groups: roster, assessments and grades, class sessions and attendance, meetings.

Only the professor assigned to a group writes in it. Directors, deans and the
rector read within their scope; enrolled students read only their own records
(see student_portal_service).
"""
from __future__ import annotations

import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlparse

from sqlalchemy import case, func, select

from ..auth.principal import Principal
from ..core.errors import ApiError, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    Assessment,
    Attendance,
    ClassSession,
    CourseSection,
    Enrollment,
    Grade,
    GradeChange,
    Meeting,
    Profile,
    Program,
    Student,
    University,
    User,
)
from .common import audit, get_section, meeting_dict, notify, now, professor_person, student_user_ids
from .room_hub import hub

ATTENDANCE_STATUSES = {"presente", "ausente", "tarde", "justificada"}


def _dec(value) -> float | None:
    return None if value is None else round(float(value), 2)


def section_detail(principal: Principal, section_id: uuid.UUID) -> dict:
    section, program = get_section(principal, section_id, "view")
    period = db.session.get(AcademicPeriod, section.period_id)
    subject = section.subject
    enrolled = int(
        db.session.scalar(
            select(func.count()).select_from(Enrollment).where(Enrollment.section_id == section.id, Enrollment.status == "inscrito")
        )
        or 0
    )
    return {
        "id": str(section.id),
        "subject": {"id": str(subject.id), "code": subject.code, "name": subject.name, "credits": subject.credits},
        "groupCode": section.group_code,
        "program": {"id": str(program.id), "name": program.name},
        "period": {"id": str(period.id), "code": period.code, "isCurrent": period.is_current, "endsOn": period.ends_on.isoformat()},
        "professor": professor_person(section.professor_id),
        "modality": section.modality,
        "status": section.status,
        "capacity": section.capacity,
        "enrolled": enrolled,
        "meetings": [meeting_dict(m) for m in section.meetings],
        "canTeach": principal.scope.teaches(section),
    }


def _running_averages(section_id: uuid.UUID, published_only: bool = False) -> dict[uuid.UUID, float | None]:
    stmt = (
        select(Grade.enrollment_id, (func.sum(Grade.score * Assessment.weight) / func.nullif(func.sum(Assessment.weight), 0)))
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .where(Assessment.section_id == section_id)
        .group_by(Grade.enrollment_id)
    )
    if published_only:
        stmt = stmt.where(Assessment.is_published.is_(True))
    return {eid: _dec(avg) for eid, avg in db.session.execute(stmt)}


def _attendance_rates(section_id: uuid.UUID) -> dict[uuid.UUID, tuple[float | None, int]]:
    rows = db.session.execute(
        select(
            Attendance.enrollment_id,
            func.count(),
            func.sum(case((Attendance.status.in_(("presente", "tarde", "justificada")), 1), else_=0)),
            func.sum(case((Attendance.status == "ausente", 1), else_=0)),
        )
        .where(Attendance.section_id == section_id)
        .group_by(Attendance.enrollment_id)
    )
    return {eid: (round(100 * attended / total, 1) if total else None, int(absent or 0)) for eid, total, attended, absent in rows}


def _require_staff(principal: Principal, section: CourseSection, program: Program, what: str) -> None:
    """The group's professor or its program's direction; never a classmate."""
    if not (principal.scope.teaches(section) or principal.scope.manages_program_id(program.id, program.faculty_id)):
        raise ApiError("forbidden", f"Solo el profesor del grupo y la dirección académica ven {what}.", 403)


def roster(principal: Principal, section_id: uuid.UUID) -> list[dict]:
    section, program = get_section(principal, section_id, "view")
    _require_staff(principal, section, program, "la lista del grupo")
    averages = _running_averages(section.id)
    attendance = _attendance_rates(section.id)
    rows = db.session.execute(
        select(Enrollment, Student, Profile, User)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Profile, Profile.id == Student.profile_id)
        .outerjoin(User, User.profile_id == Profile.id)
        .where(Enrollment.section_id == section.id, Enrollment.status == "inscrito")
        .order_by(Profile.first_surname, Profile.given_names)
    ).all()
    passing = float(db.session.get(University, principal.user.university_id).passing_grade)
    result = []
    for enrollment, student, profile, user in rows:
        rate, absences = attendance.get(enrollment.id, (None, 0))
        avg = averages.get(enrollment.id)
        result.append(
            {
                "enrollmentId": str(enrollment.id),
                "studentId": str(student.id),
                "code": student.student_code,
                "name": profile.full_name,
                "email": user.email if user else None,
                "average": avg,
                "finalGrade": _dec(enrollment.final_grade),
                "attendanceRate": rate,
                "absences": absences,
                "atRisk": (avg is not None and avg < passing) or (rate is not None and rate < 80),
            }
        )
    return result


# --- Assessments and grades ---------------------------------------------------------


def _assessment_for_teacher(principal: Principal, assessment_id: uuid.UUID) -> tuple[Assessment, CourseSection]:
    assessment = db.session.get(Assessment, assessment_id)
    if not assessment:
        raise NotFound("No existe esa evaluación.")
    section, _ = get_section(principal, assessment.section_id, "teach")
    return assessment, section


def _check_weights(section_id: uuid.UUID, weight: Decimal, exclude: uuid.UUID | None = None) -> None:
    stmt = select(func.coalesce(func.sum(Assessment.weight), 0)).where(Assessment.section_id == section_id)
    if exclude:
        stmt = stmt.where(Assessment.id != exclude)
    used = Decimal(db.session.scalar(stmt) or 0)
    if used + weight > 100:
        raise ApiError(
            "weights_exceed", f"Las ponderaciones del grupo sumarían {used + weight:.0f} %; el máximo es 100 % (ya hay {used:.0f} %).", 422
        )


def gradebook(principal: Principal, section_id: uuid.UUID) -> dict:
    section, program = get_section(principal, section_id, "view")
    _require_staff(principal, section, program, "el libro de notas")
    assessments = list(db.session.scalars(select(Assessment).where(Assessment.section_id == section.id).order_by(Assessment.due_on, Assessment.name)))
    grades = db.session.execute(
        select(Grade.assessment_id, Grade.enrollment_id, Grade.score)
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .where(Assessment.section_id == section.id)
    ).all()
    by_enrollment: dict[str, dict[str, float]] = {}
    for aid, eid, score in grades:
        by_enrollment.setdefault(str(eid), {})[str(aid)] = _dec(score)
    total_weight = sum(float(a.weight) for a in assessments)
    return {
        "assessments": [
            {
                "id": str(a.id),
                "name": a.name,
                "description": a.description,
                "weight": float(a.weight),
                "dueOn": a.due_on.isoformat() if a.due_on else None,
                "isPublished": a.is_published,
            }
            for a in assessments
        ],
        "totalWeight": total_weight,
        "students": roster(principal, section_id),
        "scores": by_enrollment,
        "canEdit": principal.scope.teaches(section),
    }


def create_assessment(principal: Principal, section_id: uuid.UUID, *, name: str, description: str | None, weight: Decimal,
                      due_on: date | None) -> Assessment:
    section, _ = get_section(principal, section_id, "teach")
    _check_weights(section.id, weight)
    assessment = Assessment(section_id=section.id, name=name.strip(), description=description, weight=weight, due_on=due_on, is_published=False)
    db.session.add(assessment)
    db.session.flush()
    return assessment


def update_assessment(principal: Principal, assessment_id: uuid.UUID, *, name: str | None, description: str | None,
                      weight: Decimal | None, due_on: date | None) -> Assessment:
    assessment, section = _assessment_for_teacher(principal, assessment_id)
    if weight is not None:
        _check_weights(section.id, weight, exclude=assessment.id)
        assessment.weight = weight
    if name is not None:
        assessment.name = name.strip()
    if description is not None:
        assessment.description = description
    if due_on is not None:
        assessment.due_on = due_on
    db.session.flush()
    return assessment


def delete_assessment(principal: Principal, assessment_id: uuid.UUID) -> None:
    assessment, _ = _assessment_for_teacher(principal, assessment_id)
    has_grades = db.session.scalar(select(func.count()).select_from(Grade).where(Grade.assessment_id == assessment.id))
    if has_grades:
        raise ApiError("assessment_has_grades", "La evaluación ya tiene notas registradas; no se puede eliminar.", 409)
    db.session.delete(assessment)
    db.session.flush()


def record_grades(principal: Principal, assessment_id: uuid.UUID, entries: list[tuple[uuid.UUID, Decimal | None]], reason: str | None) -> int:
    """Writes scores; every change to an existing score leaves an audit row."""
    assessment, section = _assessment_for_teacher(principal, assessment_id)
    valid = set(
        db.session.scalars(select(Enrollment.id).where(Enrollment.section_id == section.id, Enrollment.status == "inscrito"))
    )
    existing = {g.enrollment_id: g for g in db.session.scalars(select(Grade).where(Grade.assessment_id == assessment.id))}
    changed = 0
    for enrollment_id, score in entries:
        if enrollment_id not in valid:
            raise ApiError("invalid_enrollment", "Uno de los estudiantes no está inscrito en este grupo.", 422)
        if score is not None and not (Decimal("0") <= score <= Decimal("5")):
            raise ApiError("invalid_score", "Las notas deben estar entre 0,0 y 5,0.", 422)
        current = existing.get(enrollment_id)
        old = current.score if current else None
        if old == score:
            continue
        if current and score is None:
            db.session.delete(current)
        elif current:
            current.score = score
        elif score is not None:
            db.session.add(Grade(assessment_id=assessment.id, enrollment_id=enrollment_id, score=score))
        if current is not None:
            db.session.add(
                GradeChange(assessment_id=assessment.id, enrollment_id=enrollment_id, old_score=old, new_score=score,
                            changed_by=principal.user.id, reason=reason)
            )
        changed += 1
    db.session.flush()
    return changed


def grade_history(principal: Principal, assessment_id: uuid.UUID) -> list[dict]:
    assessment, _ = _assessment_for_teacher(principal, assessment_id)
    rows = db.session.execute(
        select(GradeChange, Profile)
        .join(Enrollment, Enrollment.id == GradeChange.enrollment_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Profile, Profile.id == Student.profile_id)
        .where(GradeChange.assessment_id == assessment.id)
        .order_by(GradeChange.changed_at.desc())
    ).all()
    return [
        {"student": p.full_name, "oldScore": _dec(c.old_score), "newScore": _dec(c.new_score), "changedAt": c.changed_at.isoformat(), "reason": c.reason}
        for c, p in rows
    ]


def publish_assessment(principal: Principal, assessment_id: uuid.UUID) -> Assessment:
    assessment, section = _assessment_for_teacher(principal, assessment_id)
    if not assessment.is_published:
        assessment.is_published = True
        db.session.flush()
        notify(student_user_ids(section.id), "notas", f"Notas publicadas: {assessment.name}",
               f"{section.subject.name}, grupo {section.group_code}.", f"/estudiante/asignaturas/{section.id}")
        audit(principal, "grades.published", "assessment", assessment.id)
    return assessment


# --- Sessions and attendance ------------------------------------------------------


def sessions(principal: Principal, section_id: uuid.UUID) -> list[dict]:
    section, program = get_section(principal, section_id, "view")
    _require_staff(principal, section, program, "las sesiones del grupo")
    rows = db.session.execute(
        select(
            ClassSession,
            func.count(Attendance.id),
            func.sum(case((Attendance.status == "ausente", 1), else_=0)),
        )
        .outerjoin(Attendance, Attendance.session_id == ClassSession.id)
        .where(ClassSession.section_id == section.id)
        .group_by(ClassSession.id)
        .order_by(ClassSession.session_date.desc())
    ).all()
    return [
        {"id": str(s.id), "date": s.session_date.isoformat(), "topic": s.topic, "recorded": int(n), "absent": int(a or 0)}
        for s, n, a in rows
    ]


def open_session(principal: Principal, section_id: uuid.UUID, session_date: date, topic: str | None) -> ClassSession:
    section, _ = get_section(principal, section_id, "teach")
    period = db.session.get(AcademicPeriod, section.period_id)
    if not (period.starts_on <= session_date <= period.ends_on):
        raise ApiError("invalid_date", f"La fecha debe estar dentro del período {period.code}.", 422)
    if session_date > date.today():
        raise ApiError("invalid_date", "No se registra asistencia de clases futuras.", 422)
    existing = db.session.scalar(
        select(ClassSession).where(ClassSession.section_id == section.id, ClassSession.session_date == session_date)
    )
    if existing:
        if topic:
            existing.topic = topic
        return existing
    session = ClassSession(section_id=section.id, session_date=session_date, topic=topic)
    db.session.add(session)
    db.session.flush()
    return session


def _session(principal: Principal, session_id: uuid.UUID, access: str) -> tuple[ClassSession, CourseSection]:
    session = db.session.get(ClassSession, session_id)
    if not session:
        raise NotFound("No existe esa sesión de clase.")
    section, _ = get_section(principal, session.section_id, access)
    return session, section


def session_attendance(principal: Principal, session_id: uuid.UUID) -> dict:
    session, section = _session(principal, session_id, "view")
    _require_staff(principal, section, db.session.get(Program, section.program_id), "la asistencia del grupo")
    marks = {a.enrollment_id: a.status for a in db.session.scalars(select(Attendance).where(Attendance.session_id == session.id))}
    rows = db.session.execute(
        select(Enrollment, Student, Profile)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Profile, Profile.id == Student.profile_id)
        .where(Enrollment.section_id == section.id, Enrollment.status == "inscrito")
        .order_by(Profile.first_surname, Profile.given_names)
    ).all()
    return {
        "id": str(session.id),
        "date": session.session_date.isoformat(),
        "topic": session.topic,
        "canEdit": principal.scope.teaches(section),
        "students": [
            {"enrollmentId": str(e.id), "code": s.student_code, "name": p.full_name, "status": marks.get(e.id)}
            for e, s, p in rows
        ],
    }


def record_attendance(principal: Principal, session_id: uuid.UUID, records: list[tuple[uuid.UUID, str]]) -> int:
    session, section = _session(principal, session_id, "teach")
    valid = set(db.session.scalars(select(Enrollment.id).where(Enrollment.section_id == section.id, Enrollment.status == "inscrito")))
    existing = {a.enrollment_id: a for a in db.session.scalars(select(Attendance).where(Attendance.session_id == session.id))}
    for enrollment_id, status in records:
        if enrollment_id not in valid:
            raise ApiError("invalid_enrollment", "Uno de los estudiantes no está inscrito en este grupo.", 422)
        if status not in ATTENDANCE_STATUSES:
            raise ApiError("invalid_status", "Estado de asistencia no válido.", 422)
        if enrollment_id in existing:
            existing[enrollment_id].status = status
        else:
            db.session.add(
                Attendance(section_id=section.id, enrollment_id=enrollment_id, session_id=session.id,
                           session_date=session.session_date, status=status)
            )
    db.session.flush()
    return len(records)


# --- Meetings -------------------------------------------------------------------------


def _meeting_dict(m: Meeting) -> dict:
    return {
        "id": str(m.id),
        "sectionId": str(m.section_id),
        "title": m.title,
        "description": m.description,
        "startsAt": m.starts_at.isoformat(),
        "durationMinutes": m.duration_minutes,
        "mode": m.mode,
        "location": m.location,
        "joinUrl": m.join_url,
        "status": m.status,
    }


def meetings(principal: Principal, section_id: uuid.UUID) -> list[dict]:
    section, _ = get_section(principal, section_id, "view")
    rows = db.session.scalars(select(Meeting).where(Meeting.section_id == section.id).order_by(Meeting.starts_at.desc()))
    return [_meeting_dict(m) for m in rows]


def create_meeting(principal: Principal, section_id: uuid.UUID, *, title: str, description: str | None, starts_at: datetime,
                   duration_minutes: int, mode: str, location: str | None, join_url: str | None, live: bool = False) -> dict:
    section, _ = get_section(principal, section_id, "teach")
    if mode == "enlace":
        parsed = urlparse(join_url or "")
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            raise ApiError("invalid_url", "Escribe el enlace completo de la reunión (https://…).", 422)
    if mode == "presencial" and not (location or "").strip():
        raise ApiError("missing_location", "Indica el lugar de la reunión presencial.", 422)
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=timezone.utc)
    if starts_at < now() - timedelta(minutes=5):
        raise ApiError("invalid_date", "La reunión debe programarse en el futuro.", 422)
    meeting = Meeting(
        section_id=section.id, created_by=principal.user.id, title=title.strip(), description=description,
        starts_at=starts_at, duration_minutes=duration_minutes, mode=mode,
        location=(location or "").strip() or None, join_url=join_url if mode in ("enlace", "integrada") else None,
    )
    db.session.add(meeting)
    db.session.flush()
    if mode == "integrada":
        meeting.join_url = f"/sala/{meeting.id}"  # UniHub's own room, opened by the app itself
    if live:
        notify(student_user_ids(section.id), "reunion", f"En vivo: {section.subject.name}",
               f"{principal.user.profile.full_name} inició la clase en vivo. Entra a la sala.", meeting.join_url)
    else:
        notify(student_user_ids(section.id), "reunion", f"Nueva reunión: {meeting.title}",
               f"{section.subject.name}, grupo {section.group_code}.", f"/estudiante/asignaturas/{section.id}")
    return _meeting_dict(meeting)


def start_meeting_now(principal: Principal, section_id: uuid.UUID) -> dict:
    """One click: a UniHub video room that starts now, announced to the group."""
    section, _ = get_section(principal, section_id, "teach")
    return create_meeting(
        principal, section_id, title=f"Clase en vivo · {section.subject.name}", description=None, starts_at=now(),
        duration_minutes=60, mode="integrada", location=None, join_url=None, live=True,
    )


def cancel_meeting(principal: Principal, meeting_id: uuid.UUID) -> dict:
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        raise NotFound("No existe esa reunión.")
    section, _ = get_section(principal, meeting.section_id, "teach")
    if meeting.status != "cancelada":
        meeting.status = "cancelada"
        db.session.flush()
        # Whoever is live right now (if the professor cancels from the course page instead of the room
        # itself) must be disconnected too: a cancelled meeting is over for everyone, not just closed to
        # new joins.
        if meeting.mode == "integrada":
            hub.end(str(meeting.id))
        notify(student_user_ids(section.id), "reunion", f"Reunión cancelada: {meeting.title}",
               f"{section.subject.name}, grupo {section.group_code}.", f"/estudiante/asignaturas/{section.id}")
    return _meeting_dict(meeting)


def _hosted_room(principal: Principal, meeting_id: uuid.UUID) -> Meeting:
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting:
        raise NotFound("No existe esa reunión.")
    get_section(principal, meeting.section_id, "teach")
    if meeting.mode != "integrada":
        raise ApiError("not_a_room", "Solo las reuniones con sala de UniHub admiten enlace de invitación.", 422)
    return meeting


def create_guest_invite(principal: Principal, meeting_id: uuid.UUID) -> str:
    """The secret of the invitation link (created on first use, then the same one is reused)."""
    meeting = _hosted_room(principal, meeting_id)
    if meeting.status == "cancelada":
        raise ApiError("meeting_cancelled", "La reunión está cancelada.", 409)
    if not meeting.guest_token:
        meeting.guest_token = secrets.token_urlsafe(24)
        db.session.flush()
        audit(principal, "meeting.guest_invite_created", "meeting", meeting.id, {})
    return meeting.guest_token


def revoke_guest_invite(principal: Principal, meeting_id: uuid.UUID) -> None:
    """Kills the link: nobody can enter with it again (people already inside stay until they leave)."""
    meeting = _hosted_room(principal, meeting_id)
    if meeting.guest_token:
        meeting.guest_token = None
        db.session.flush()
        audit(principal, "meeting.guest_invite_revoked", "meeting", meeting.id, {})
