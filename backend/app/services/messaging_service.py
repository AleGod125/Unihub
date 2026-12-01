"""Conversations between members of the university, group channels, notifications and announcements.

Who may open a private conversation with whom follows the institution's
structure (COMMUNICATION_POLICY): close academic relations, never an open
channel to everyone. Once a conversation exists, its members can reply.
A member check guards every read and every write.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import and_, func, or_, select, update

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden, NotFound
from ..extensions import db
from ..models import (
    Conversation,
    ConversationMember,
    CourseSection,
    Enrollment,
    Faculty,
    Message,
    Notification,
    Professor,
    Profile,
    Program,
    RoleAssignment,
    Student,
    User,
)
from .common import get_section, notify, now

# Which roles each role may start a private conversation with, and how they must be related.
# "relacion" means an academic link (same group, program or faculty); "todos" means any user of that role.
COMMUNICATION_POLICY: dict[str, dict[str, str]] = {
    "estudiante": {"profesor": "relacion", "director": "relacion", "decano": "relacion"},
    "profesor": {"estudiante": "relacion", "profesor": "relacion", "director": "relacion", "decano": "relacion"},
    "director": {"estudiante": "relacion", "profesor": "relacion", "director": "relacion", "decano": "relacion"},
    "decano": {"estudiante": "relacion", "profesor": "relacion", "director": "relacion", "decano": "todos", "rector": "todos"},
    "rector": {"decano": "todos", "director": "todos"},
}


def _person_rows(user_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict]:
    if not user_ids:
        return {}
    rows = db.session.execute(
        select(User, Profile).join(Profile, Profile.id == User.profile_id).where(User.id.in_(user_ids))
    ).all()
    roles: dict[uuid.UUID, list[str]] = {}
    for user_id, role in db.session.execute(
        select(RoleAssignment.user_id, RoleAssignment.role).where(RoleAssignment.user_id.in_(user_ids), RoleAssignment.ends_on.is_(None))
    ):
        roles.setdefault(user_id, []).append(role)
    return {u.id: {"userId": str(u.id), "name": p.full_name, "email": u.email, "roles": roles.get(u.id, [])} for u, p in rows}


def _related_user_ids(principal: Principal) -> set[uuid.UUID]:
    """Users this person may open a private conversation with, following the policy."""
    scope = principal.scope
    me = principal.user
    allowed: set[uuid.UUID] = set()
    my_roles = set(principal.role_names)
    wanted: dict[str, str] = {}
    for role in my_roles:
        for target, rule in COMMUNICATION_POLICY.get(role, {}).items():
            if wanted.get(target) != "todos":
                wanted[target] = rule

    def users_with_role(role: str, extra=None):
        stmt = select(RoleAssignment.user_id).join(User, User.id == RoleAssignment.user_id).where(
            RoleAssignment.role == role, RoleAssignment.ends_on.is_(None), User.university_id == me.university_id, User.status != "disabled"
        )
        if extra is not None:
            stmt = stmt.where(extra)
        return set(db.session.scalars(stmt))

    my_programs: set[uuid.UUID] = set(scope.program_ids)
    my_faculties: set[uuid.UUID] = set(scope.faculty_ids)
    if scope.student_id:
        student = db.session.get(Student, scope.student_id)
        my_programs.add(student.program_id)
        my_faculties.add(db.session.get(Program, student.program_id).faculty_id)
    if scope.professor_id:
        professor = db.session.get(Professor, scope.professor_id)
        my_faculties.add(professor.faculty_id)
        my_programs |= set(db.session.scalars(select(CourseSection.program_id).where(CourseSection.professor_id == professor.id)))
    faculty_programs = set(db.session.scalars(select(Program.id).where(Program.faculty_id.in_(my_faculties)))) if my_faculties else set()

    for target, rule in wanted.items():
        if rule == "todos":
            allowed |= users_with_role(target)
            continue
        if target == "decano":
            allowed |= users_with_role("decano", RoleAssignment.faculty_id.in_(my_faculties)) if my_faculties else set()
        elif target == "director":
            programs = my_programs | (faculty_programs if (scope.faculty_ids or scope.professor_id or scope.program_ids) else set())
            allowed |= users_with_role("director", RoleAssignment.program_id.in_(programs)) if programs else set()
        elif target == "profesor":
            if scope.student_id:
                allowed |= set(db.session.scalars(
                    select(User.id).join(Profile, Profile.id == User.profile_id).join(Professor, Professor.profile_id == Profile.id)
                    .join(CourseSection, CourseSection.professor_id == Professor.id)
                    .join(Enrollment, Enrollment.section_id == CourseSection.id)
                    .where(Enrollment.student_id == scope.student_id)
                ))
            if my_faculties and (scope.faculty_ids or scope.program_ids or scope.professor_id):
                allowed |= set(db.session.scalars(
                    select(User.id).join(Profile, Profile.id == User.profile_id).join(Professor, Professor.profile_id == Profile.id)
                    .where(Professor.faculty_id.in_(my_faculties))
                ))
        elif target == "estudiante":
            if scope.professor_id:
                allowed |= set(db.session.scalars(
                    select(User.id).join(Profile, Profile.id == User.profile_id).join(Student, Student.profile_id == Profile.id)
                    .join(Enrollment, Enrollment.student_id == Student.id)
                    .join(CourseSection, CourseSection.id == Enrollment.section_id)
                    .where(CourseSection.professor_id == scope.professor_id)
                ))
            programs = set(scope.program_ids) | (faculty_programs if scope.faculty_ids else set())
            if programs:
                allowed |= set(db.session.scalars(
                    select(User.id).join(Profile, Profile.id == User.profile_id).join(Student, Student.profile_id == Profile.id)
                    .where(Student.program_id.in_(programs))
                ))
    allowed.discard(me.id)
    return allowed


def contacts(principal: Principal, query: str | None, limit: int = 20) -> list[dict]:
    if not query or len(query.strip()) < 2:
        return []
    allowed = _related_user_ids(principal)
    if not allowed:
        return []
    like = f"%{query.strip().lower()}%"
    ids = list(db.session.scalars(
        select(User.id).join(Profile, Profile.id == User.profile_id)
        .where(User.id.in_(allowed),
               or_(func.lower(Profile.given_names + " " + Profile.first_surname + " " + func.coalesce(Profile.second_surname, "")).like(like),
                   func.lower(User.email).like(like)))
        .order_by(Profile.first_surname)
        .limit(limit)
    ))
    people = _person_rows(ids)
    return [people[i] for i in ids if i in people]


def _member(conversation_id: uuid.UUID, user_id: uuid.UUID) -> tuple[Conversation, ConversationMember]:
    conversation = db.session.get(Conversation, conversation_id)
    if not conversation:
        raise NotFound("No existe esa conversación.")
    member = db.session.get(ConversationMember, (conversation.id, user_id))
    if not member:
        # Same answer as a missing conversation: existence is not leaked.
        raise NotFound("No existe esa conversación.")
    return conversation, member


def start_private(principal: Principal, user_id: uuid.UUID) -> dict:
    if user_id == principal.user.id:
        raise ApiError("invalid_contact", "No puedes abrir una conversación contigo mismo.", 422)
    other = db.session.get(User, user_id)
    if not other or other.university_id != principal.user.university_id:
        raise NotFound("No existe esa persona.")
    existing = db.session.scalar(
        select(Conversation.id)
        .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(Conversation.kind == "privada", ConversationMember.user_id.in_([principal.user.id, user_id]))
        .group_by(Conversation.id)
        .having(func.count() == 2)
    )
    if existing:
        return conversation_summary(principal, existing)
    if user_id not in _related_user_ids(principal):
        raise Forbidden("La política de comunicación de tu universidad no permite iniciar esta conversación. Usa el canal formal correspondiente.")
    conversation = Conversation(university_id=principal.user.university_id, kind="privada", created_by=principal.user.id)
    db.session.add(conversation)
    db.session.flush()
    db.session.add_all([
        ConversationMember(conversation_id=conversation.id, user_id=principal.user.id),
        ConversationMember(conversation_id=conversation.id, user_id=user_id),
    ])
    db.session.flush()
    return conversation_summary(principal, conversation.id)


def group_conversation(principal: Principal, section_id: uuid.UUID) -> dict:
    """The group's channel: its professor and enrolled students. Membership follows the roster."""
    section, _ = get_section(principal, section_id, "view")
    if not (principal.scope.teaches(section) or principal.scope.enrolled_in(section)):
        raise Forbidden("El canal del grupo es para su profesor y sus estudiantes.")
    conversation = db.session.scalar(select(Conversation).where(Conversation.kind == "grupo", Conversation.section_id == section.id))
    if not conversation:
        conversation = Conversation(
            university_id=principal.user.university_id, kind="grupo", section_id=section.id,
            title=f"{section.subject.name} · Grupo {section.group_code}", created_by=principal.user.id,
        )
        db.session.add(conversation)
        db.session.flush()
    expected = set(db.session.scalars(
        select(User.id).join(Profile, Profile.id == User.profile_id).join(Student, Student.profile_id == Profile.id)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .where(Enrollment.section_id == section.id, Enrollment.status == "inscrito")
    ))
    if section.professor_id:
        prof_user = db.session.scalar(
            select(User.id).join(Profile, Profile.id == User.profile_id).join(Professor, Professor.profile_id == Profile.id)
            .where(Professor.id == section.professor_id)
        )
        if prof_user:
            expected.add(prof_user)
    current = set(db.session.scalars(select(ConversationMember.user_id).where(ConversationMember.conversation_id == conversation.id)))
    for uid in expected - current:
        db.session.add(ConversationMember(conversation_id=conversation.id, user_id=uid))
    for uid in current - expected:
        db.session.delete(db.session.get(ConversationMember, (conversation.id, uid)))
    db.session.flush()
    return conversation_summary(principal, conversation.id)


def conversation_summary(principal: Principal, conversation_id: uuid.UUID) -> dict:
    conversation, member = _member(conversation_id, principal.user.id)
    others = list(db.session.scalars(
        select(ConversationMember.user_id).where(ConversationMember.conversation_id == conversation.id, ConversationMember.user_id != principal.user.id)
    ))
    last = db.session.scalar(select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at.desc()).limit(1))
    unread_q = select(func.count()).select_from(Message).where(Message.conversation_id == conversation.id, Message.sender_id != principal.user.id)
    if member.last_read_at:
        unread_q = unread_q.where(Message.created_at > member.last_read_at)
    people = _person_rows(others[:3]) if conversation.kind == "privada" else {}
    return {
        "id": str(conversation.id),
        "kind": conversation.kind,
        "title": conversation.title or ", ".join(p["name"] for p in people.values()) or "Conversación",
        "sectionId": str(conversation.section_id) if conversation.section_id else None,
        "participants": list(people.values()),
        "memberCount": len(others) + 1,
        "lastMessage": {"body": last.body[:140], "createdAt": last.created_at.isoformat(), "mine": last.sender_id == principal.user.id} if last else None,
        "unread": int(db.session.scalar(unread_q) or 0),
    }


def list_conversations(principal: Principal) -> list[dict]:
    ids = list(db.session.scalars(
        select(Conversation.id)
        .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
        .where(ConversationMember.user_id == principal.user.id)
        .order_by(Conversation.last_message_at.desc().nulls_last(), Conversation.created_at.desc())
        .limit(100)
    ))
    return [conversation_summary(principal, cid) for cid in ids]


def messages(principal: Principal, conversation_id: uuid.UUID, before: datetime | None, limit: int = 50) -> dict:
    conversation, _ = _member(conversation_id, principal.user.id)
    stmt = select(Message).where(Message.conversation_id == conversation.id)
    if before:
        stmt = stmt.where(Message.created_at < before)
    rows = list(db.session.scalars(stmt.order_by(Message.created_at.desc()).limit(limit)))
    rows.reverse()
    people = _person_rows(list({m.sender_id for m in rows if m.sender_id}))
    return {
        "conversation": conversation_summary(principal, conversation.id),
        "messages": [
            {"id": str(m.id), "body": m.body, "createdAt": m.created_at.isoformat(), "mine": m.sender_id == principal.user.id,
             "sender": people.get(m.sender_id, {"name": "Usuario retirado"})["name"]}
            for m in rows
        ],
        "hasMore": len(rows) == limit,
    }


def send(principal: Principal, conversation_id: uuid.UUID, body: str) -> dict:
    conversation, _ = _member(conversation_id, principal.user.id)
    body = (body or "").strip()
    if not body:
        raise ApiError("empty_message", "Escribe un mensaje.", 422)
    if len(body) > 4000:
        raise ApiError("message_too_long", "El mensaje supera los 4.000 caracteres.", 422)
    message = Message(conversation_id=conversation.id, sender_id=principal.user.id, body=body)
    db.session.add(message)
    db.session.flush()
    conversation.last_message_at = message.created_at or now()
    me = db.session.get(ConversationMember, (conversation.id, principal.user.id))
    me.last_read_at = message.created_at or now()
    if conversation.kind == "privada":
        others = db.session.scalars(
            select(ConversationMember.user_id).where(ConversationMember.conversation_id == conversation.id, ConversationMember.user_id != principal.user.id)
        )
        sender = db.session.get(Profile, principal.user.profile_id).full_name
        notify(list(others), "mensaje", f"Nuevo mensaje de {sender}", body[:140], None)
    db.session.flush()
    return {"id": str(message.id), "body": message.body, "createdAt": message.created_at.isoformat(), "mine": True,
            "sender": db.session.get(Profile, principal.user.profile_id).full_name}


def mark_read(principal: Principal, conversation_id: uuid.UUID) -> None:
    _, member = _member(conversation_id, principal.user.id)
    member.last_read_at = now()
    db.session.flush()


def unread_total(principal: Principal) -> int:
    return int(db.session.scalar(
        select(func.count())
        .select_from(Message)
        .join(ConversationMember, and_(ConversationMember.conversation_id == Message.conversation_id, ConversationMember.user_id == principal.user.id))
        .where(Message.sender_id != principal.user.id,
               or_(ConversationMember.last_read_at.is_(None), Message.created_at > ConversationMember.last_read_at))
    ) or 0)


# --- Notifications and announcements --------------------------------------------------


def notifications(principal: Principal, limit: int = 30) -> dict:
    rows = db.session.scalars(
        select(Notification).where(Notification.user_id == principal.user.id).order_by(Notification.created_at.desc()).limit(limit)
    )
    unread = db.session.scalar(
        select(func.count()).select_from(Notification).where(Notification.user_id == principal.user.id, Notification.read_at.is_(None))
    )
    return {
        "unread": int(unread or 0),
        "unreadMessages": unread_total(principal),
        "items": [
            {"id": str(n.id), "kind": n.kind, "title": n.title, "body": n.body, "link": n.link,
             "createdAt": n.created_at.isoformat(), "read": n.read_at is not None}
            for n in rows
        ],
    }


def mark_notifications_read(principal: Principal, ids: list[uuid.UUID] | None) -> None:
    stmt = update(Notification).where(Notification.user_id == principal.user.id, Notification.read_at.is_(None))
    if ids:
        stmt = stmt.where(Notification.id.in_(ids))
    db.session.execute(stmt.values(read_at=now()))


def announce(principal: Principal, title: str, body: str, faculty_id: uuid.UUID | None) -> int:
    """Institutional announcement: the rector to the university, a dean to their faculty."""
    scope = principal.scope
    me = principal.user
    if faculty_id:
        faculty = db.session.get(Faculty, faculty_id)
        if not faculty or not scope.allows_faculty(faculty):
            raise Forbidden("Solo puedes anunciar en tu facultad.")
        programs = select(Program.id).where(Program.faculty_id == faculty.id)
        audience = set(db.session.scalars(
            select(User.id).join(Profile, Profile.id == User.profile_id).join(Student, Student.profile_id == Profile.id)
            .where(Student.program_id.in_(programs), Student.status == "activo")
        )) | set(db.session.scalars(
            select(User.id).join(Profile, Profile.id == User.profile_id).join(Professor, Professor.profile_id == Profile.id)
            .where(Professor.faculty_id == faculty.id)
        ))
        prefix = faculty.name
    else:
        if not scope.whole_university:
            raise Forbidden("Solo la rectoría publica anuncios para toda la universidad.")
        audience = set(db.session.scalars(select(User.id).where(User.university_id == me.university_id, User.status != "disabled")))
        prefix = "Rectoría"
    audience.discard(me.id)
    sent = notify(audience, "anuncio", f"{prefix}: {title.strip()}", body.strip(), None)
    return sent
