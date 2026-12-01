"""Who may enter a UniHub video room, and when. The live media never touches the server (see room_hub)."""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select

from ..auth.principal import Principal
from ..core.errors import Forbidden, NotFound
from ..extensions import db
from ..models import CourseSection, Enrollment, Meeting, Program
from .common import now, professor_person
from .teaching_service import _meeting_dict

STUDENT_EARLY = timedelta(minutes=15)
HOST_EARLY = timedelta(minutes=60)
LATE_GRACE = timedelta(minutes=60)
LIVE_EARLY = timedelta(minutes=10)


def _window(meeting: Meeting, role: str):
    opens = meeting.starts_at - (HOST_EARLY if role == "host" else STUDENT_EARLY)
    closes = meeting.starts_at + timedelta(minutes=meeting.duration_minutes) + LATE_GRACE
    return opens, closes


def room_for(principal: Principal, meeting_id: uuid.UUID) -> tuple[Meeting, CourseSection, str]:
    """The meeting plus the caller's role in it; anyone who is not the group's professor or a student of it gets 403."""
    meeting = db.session.get(Meeting, meeting_id)
    section = db.session.get(CourseSection, meeting.section_id) if meeting else None
    if not meeting or meeting.mode != "integrada" or db.session.get(Program, section.program_id).faculty.university_id != principal.user.university_id:
        raise NotFound("No existe esa sala.")
    scope = principal.scope
    if scope.teaches(section):
        return meeting, section, "host"
    if scope.enrolled_in(section):
        return meeting, section, "student"
    raise Forbidden("Esta sala es solo para el grupo de la clase.")


def join_state(meeting: Meeting, role: str) -> tuple[bool, str | None]:
    if meeting.status == "cancelada":
        return False, "cancelled"
    opens, closes = _window(meeting, role)
    moment = now()
    if moment < opens:
        return False, "not_open_yet"
    if moment > closes:
        return False, "ended"
    return True, None


def room_info(principal: Principal, meeting_id: uuid.UUID) -> dict:
    meeting, section, role = room_for(principal, meeting_id)
    can_join, reason = join_state(meeting, role)
    opens, closes = _window(meeting, role)
    host = professor_person(section.professor_id)
    return {
        **_meeting_dict(meeting), "subject": section.subject.name, "groupCode": section.group_code,
        "hostName": host["name"] if host else None, "role": role, "canJoin": can_join, "reason": reason,
        "opensAt": opens.isoformat(), "closesAt": closes.isoformat(),
    }


GUEST_NAME_MAX = 60


def guest_room(token: str) -> Meeting:
    """The room an invitation link opens. Unknown, revoked or non-room links all look the same on purpose."""
    meeting = db.session.scalar(select(Meeting).where(Meeting.guest_token == token)) if 0 < len(token) <= 64 else None
    if not meeting or meeting.mode != "integrada":
        raise NotFound("Este enlace de invitación no es válido o ya no está activo.")
    return meeting


def guest_info(token: str) -> dict:
    """What an invited person (no account) may know before entering: the same window as a student, nothing about the group."""
    meeting = guest_room(token)
    section = db.session.get(CourseSection, meeting.section_id)
    can_join, reason = join_state(meeting, "guest")
    opens, closes = _window(meeting, "guest")
    host = professor_person(section.professor_id)
    return {
        "title": meeting.title, "subject": section.subject.name, "hostName": host["name"] if host else None,
        "role": "guest", "canJoin": can_join, "reason": reason,
        "opensAt": opens.isoformat(), "closesAt": closes.isoformat(),
    }


def guest_display_name(raw: str | None) -> str | None:
    """A guest types their own name, so it is cleaned (no control characters, bounded) and always marked as a guest."""
    name = " ".join("".join(c for c in (raw or "") if c.isprintable()).split())[:GUEST_NAME_MAX].strip()
    return f"{name} (invitado)" if len(name) >= 2 else None


def live_meetings(principal: Principal) -> list[dict]:
    """Rooms that are on right now in the caller's groups: the 'En vivo' quick access."""
    scope = principal.scope
    moment = now()
    taught = select(CourseSection.id).where(CourseSection.professor_id == scope.professor_id) if scope.professor_id else None
    studying = (
        select(Enrollment.section_id).where(Enrollment.student_id == scope.student_id, Enrollment.status == "inscrito")
        if scope.student_id else None
    )
    items = []
    for ids, is_host in ((taught, True), (studying, False)):
        if ids is None:
            continue
        for m in db.session.scalars(
            select(Meeting).where(
                Meeting.section_id.in_(ids), Meeting.mode == "integrada", Meeting.status == "programada",
                Meeting.starts_at <= moment + LIVE_EARLY,
            ).order_by(Meeting.starts_at.desc()).limit(10)
        ):
            if m.starts_at + timedelta(minutes=m.duration_minutes) < moment:
                continue
            section = db.session.get(CourseSection, m.section_id)
            host = professor_person(section.professor_id)
            items.append({
                "id": str(m.id), "title": m.title, "sectionId": str(section.id), "subject": section.subject.name,
                "groupCode": section.group_code, "hostName": host["name"] if host else None,
                "startsAt": m.starts_at.isoformat(), "durationMinutes": m.duration_minutes, "joinUrl": m.join_url, "isHost": is_host,
            })
    return items
