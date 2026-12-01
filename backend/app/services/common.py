"""Helpers shared by the academic services: group access, timetables, audit and notifications."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, Literal

from sqlalchemy import select

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    AuditEvent,
    CourseSection,
    Enrollment,
    Notification,
    Professor,
    Profile,
    Program,
    SectionMeeting,
    University,
    User,
)

WEEKDAYS = {1: "Lunes", 2: "Martes", 3: "Miércoles", 4: "Jueves", 5: "Viernes", 6: "Sábado", 7: "Domingo"}

Access = Literal["view", "teach", "manage"]


def now() -> datetime:
    return datetime.now(timezone.utc)


def university_of(principal: Principal) -> University:
    return db.session.get(University, principal.user.university_id)


def get_section(principal: Principal, section_id: uuid.UUID, access: Access = "view") -> tuple[CourseSection, Program]:
    """A group the caller may use at the requested level.

    view: rector, the program's dean or director, its professor or an enrolled student.
    teach: only the professor assigned to the group.
    manage: rector, the program's dean or director.
    """
    section = db.session.get(CourseSection, section_id)
    if not section:
        raise NotFound("No existe ese grupo.")
    program = db.session.get(Program, section.program_id)
    if program.faculty.university_id != principal.user.university_id:
        raise NotFound("No existe ese grupo.")
    scope = principal.scope
    if access == "teach":
        allowed = scope.teaches(section)
    elif access == "manage":
        allowed = scope.manages_program_id(program.id, program.faculty_id)
    else:
        allowed = scope.can_view_section(section, program)
    if not allowed:
        raise Forbidden("No tienes acceso a este grupo.")
    return section, program


def professor_person(professor_id: uuid.UUID | None) -> dict | None:
    if not professor_id:
        return None
    row = db.session.execute(
        select(Professor, Profile, User)
        .join(Profile, Profile.id == Professor.profile_id)
        .outerjoin(User, User.profile_id == Profile.id)
        .where(Professor.id == professor_id)
    ).first()
    if not row:
        return None
    professor, profile, user = row
    return {"id": str(professor.id), "userId": str(user.id) if user else None, "name": profile.full_name,
            "email": user.email if user else None}


# --- Timetables -----------------------------------------------------------------


def parse_time(value: str, label: str) -> time:
    try:
        hours, minutes = (int(part) for part in value.split(":")[:2])
        return time(hours, minutes)
    except (ValueError, AttributeError) as err:
        raise ApiError("invalid_time", f"Hora inválida en {label}: usa HH:MM.", 422) from err


def overlaps(a_start: time, a_end: time, b_start: time, b_end: time) -> bool:
    return a_start < b_end and b_start < a_end


def meeting_dict(m: SectionMeeting) -> dict:
    return {
        "id": str(m.id),
        "weekday": m.weekday,
        "weekdayLabel": WEEKDAYS[m.weekday],
        "startsAt": m.starts_at.strftime("%H:%M"),
        "endsAt": m.ends_at.strftime("%H:%M"),
        "room": m.room,
    }


def section_meetings(section_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, list[SectionMeeting]]:
    ids = list(section_ids)
    result: dict[uuid.UUID, list[SectionMeeting]] = {i: [] for i in ids}
    if not ids:
        return result
    for m in db.session.scalars(
        select(SectionMeeting).where(SectionMeeting.section_id.in_(ids)).order_by(SectionMeeting.weekday, SectionMeeting.starts_at)
    ):
        result[m.section_id].append(m)
    return result


def enrolled_count(section_id: uuid.UUID) -> int:
    from sqlalchemy import func

    return int(
        db.session.scalar(
            select(func.count()).select_from(Enrollment).where(Enrollment.section_id == section_id, Enrollment.status == "inscrito")
        )
        or 0
    )


def period_by_id(period_id: uuid.UUID, university_id: uuid.UUID) -> AcademicPeriod:
    period = db.session.get(AcademicPeriod, period_id)
    if not period or period.university_id != university_id:
        raise NotFound("No existe ese período académico.")
    return period


# --- Audit and notifications ---------------------------------------------------------


def audit(principal: Principal, action: str, entity: str, entity_id: uuid.UUID | None = None, details: dict | None = None) -> None:
    db.session.add(
        AuditEvent(
            university_id=principal.user.university_id,
            actor_id=principal.user.id,
            action=action,
            entity=entity,
            entity_id=entity_id,
            details=details,
        )
    )


def notify(user_ids: Iterable[uuid.UUID], kind: str, title: str, body: str | None = None, link: str | None = None) -> int:
    """In-app notifications. External channels (e-mail, push) plug in here once configured."""
    rows = [
        {"id": uuid.uuid4(), "user_id": uid, "kind": kind, "title": title, "body": body, "link": link}
        for uid in {u for u in user_ids if u}
    ]
    if rows:
        from sqlalchemy import insert

        db.session.execute(insert(Notification), rows)
    return len(rows)


def student_user_ids(section_id: uuid.UUID) -> list[uuid.UUID]:
    from ..models import Student

    return list(
        db.session.scalars(
            select(User.id)
            .join(Profile, Profile.id == User.profile_id)
            .join(Student, Student.profile_id == Profile.id)
            .join(Enrollment, Enrollment.student_id == Student.id)
            .where(Enrollment.section_id == section_id, Enrollment.status == "inscrito")
        )
    )


def professor_user_id(professor_id: uuid.UUID | None) -> uuid.UUID | None:
    if not professor_id:
        return None
    return db.session.scalar(
        select(User.id).join(Profile, Profile.id == User.profile_id).join(Professor, Professor.profile_id == Profile.id).where(
            Professor.id == professor_id
        )
    )


def upcoming_classes(sections: list[CourseSection], meetings: dict, days: int = 7) -> list[dict]:
    """The next class meetings over the coming week; today's classes that already ended are left out."""
    today = date.today()
    upcoming = []
    for offset in range(days):
        day = today + timedelta(days=offset)
        for s in sections:
            for m in meetings[s.id]:
                if m.weekday == day.isoweekday():
                    upcoming.append(
                        {"date": day.isoformat(), "weekdayLabel": WEEKDAYS[m.weekday], "startsAt": m.starts_at.strftime("%H:%M"),
                         "endsAt": m.ends_at.strftime("%H:%M"), "room": m.room, "subject": s.subject.name,
                         "sectionId": str(s.id), "groupCode": s.group_code}
                    )
    upcoming.sort(key=lambda c: (c["date"], c["startsAt"]))
    current_time = datetime.now().strftime("%H:%M")
    return [c for c in upcoming if not (c["date"] == today.isoformat() and c["endsAt"] < current_time)][:8]
