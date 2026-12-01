"""Conversations, notifications and institutional announcements."""
from __future__ import annotations

import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..extensions import db
from ..schemas.requests import AnnouncementIn, ConversationStart, MessageIn, NotificationsRead
from ..services import messaging_service
from ._helpers import json_body

bp = Blueprint("communication", __name__)


@bp.get("/contacts")
@require_permission("messages.use")
def contacts():
    return jsonify(messaging_service.contacts(current_principal(), request.args.get("q")))


@bp.get("/conversations")
@require_permission("messages.use")
def conversations():
    return jsonify(messaging_service.list_conversations(current_principal()))


@bp.post("/conversations")
@require_permission("messages.use")
def start_conversation():
    body = ConversationStart.model_validate(json_body())
    result = messaging_service.start_private(current_principal(), body.user_id)
    db.session.commit()
    return jsonify(result), 201


@bp.get("/sections/<uuid:section_id>/conversation")
@require_permission("messages.use")
def section_conversation(section_id: uuid.UUID):
    result = messaging_service.group_conversation(current_principal(), section_id)
    db.session.commit()
    return jsonify(result)


@bp.get("/conversations/<uuid:conversation_id>/messages")
@require_permission("messages.use")
def conversation_messages(conversation_id: uuid.UUID):
    before = request.args.get("before")
    try:
        before_dt = datetime.fromisoformat(before) if before else None
    except ValueError as err:
        raise ApiError("invalid_request", "El parámetro before no es válido.", 422) from err
    return jsonify(messaging_service.messages(current_principal(), conversation_id, before_dt))


@bp.post("/conversations/<uuid:conversation_id>/messages")
@require_permission("messages.use")
def send_message(conversation_id: uuid.UUID):
    body = MessageIn.model_validate(json_body())
    result = messaging_service.send(current_principal(), conversation_id, body.body)
    db.session.commit()
    return jsonify(result), 201


@bp.post("/conversations/<uuid:conversation_id>/read")
@require_permission("messages.use")
def read_conversation(conversation_id: uuid.UUID):
    messaging_service.mark_read(current_principal(), conversation_id)
    db.session.commit()
    return jsonify({"status": "read"})


@bp.get("/notifications")
@require_permission("notifications.read")
def notifications():
    return jsonify(messaging_service.notifications(current_principal()))


@bp.post("/notifications/read")
@require_permission("notifications.read")
def read_notifications():
    body = NotificationsRead.model_validate(json_body())
    messaging_service.mark_notifications_read(current_principal(), body.ids)
    db.session.commit()
    return jsonify({"status": "read"})


@bp.post("/announcements")
@require_permission("faculties.read")
def announce():
    body = AnnouncementIn.model_validate(json_body())
    sent = messaging_service.announce(current_principal(), body.title, body.body, body.faculty_id)
    db.session.commit()
    return jsonify({"recipients": sent}), 201
