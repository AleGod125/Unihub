"""UniHub video rooms: access info, "live now" list and the signaling WebSocket."""
from __future__ import annotations

import uuid
from urllib.parse import urlparse

from flask import Blueprint, Flask, current_app, g, jsonify, request
from flask_sock import Sock

from ..auth.decorators import login_required
from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..extensions import db
from ..services import room_service
from ..services.room_hub import RoomFull, hub, ice_servers

bp = Blueprint("rooms", __name__)
sock = Sock()


@bp.get("/meetings/<uuid:meeting_id>")
@login_required
def room_info(meeting_id: uuid.UUID):
    return jsonify(room_service.room_info(current_principal(), meeting_id))


@bp.get("/guest/rooms/<token>")
def guest_room_info(token: str):
    """Public: the invitation link is the credential."""
    return jsonify(room_service.guest_info(token))


@bp.get("/me/live")
@login_required
def live():
    return jsonify(room_service.live_meetings(current_principal()))


def _origin_ok() -> bool:
    """Reject sockets opened from a foreign page (browsers always send Origin on WebSocket handshakes)."""
    origin = request.headers.get("Origin")
    if not origin:
        return False
    allowed = {request.host, request.headers.get("X-Forwarded-Host", "")}
    return urlparse(origin).netloc in allowed or origin in current_app.config["WS_ALLOWED_ORIGINS"]


def _room_socket(ws, meeting_id: uuid.UUID) -> None:
    principal = g.get("principal")
    if not _origin_ok():
        return ws.close(4403, "origin")
    if principal is None:
        return ws.close(4401, "unauthorized")
    try:
        meeting, _section, role = room_service.room_for(principal, meeting_id)
    except ApiError:
        return ws.close(4403, "forbidden")
    if not room_service.join_state(meeting, role)[0]:
        return ws.close(4403, "closed")
    name, user_id, room = principal.user.profile.full_name, str(principal.user.id), str(meeting.id)
    db.session.remove()  # a call lasts an hour: do not pin a database connection to the socket
    _serve_peer(ws, room, name, role, user_id)


def _guest_room_socket(ws, token: str) -> None:
    if not _origin_ok():
        return ws.close(4403, "origin")
    name = room_service.guest_display_name(request.args.get("name"))
    if not name:
        return ws.close(4400, "name")
    try:
        meeting = room_service.guest_room(token)
    except ApiError:
        return ws.close(4403, "forbidden")
    if not room_service.join_state(meeting, "guest")[0]:
        return ws.close(4403, "closed")
    room = str(meeting.id)
    db.session.remove()
    _serve_peer(ws, room, name, "guest", f"guest:{uuid.uuid4().hex[:10]}")


def _serve_peer(ws, room: str, name: str, role: str, user_id: str) -> None:
    config = current_app.config
    try:
        peer = hub.join(room, ws, name=name, role=role, user_id=user_id,
                        max_peers=config["ROOM_MAX_PEERS"], ice_servers=ice_servers(config))
    except RoomFull:
        return ws.close(4409, "full")
    try:
        while True:
            raw = ws.receive()
            if raw is None or not hub.handle(room, peer, raw):
                break
    except Exception:  # noqa: BLE001 - a dropped connection is the normal way out
        pass
    finally:
        hub.leave(room, peer)


def register_room_socket(app: Flask) -> None:
    sock.init_app(app)
    sock.route(f"{app.config['API_PREFIX']}/v1/rooms/<uuid:meeting_id>/ws")(_room_socket)
    sock.route(f"{app.config['API_PREFIX']}/v1/rooms/guest/<token>/ws")(_guest_room_socket)
