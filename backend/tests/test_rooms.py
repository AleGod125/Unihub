"""UniHub's own video rooms: who may enter, when, the "live now" list and the signaling hub."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Meeting, Notification
from app.services.common import now
from app.services.room_hub import Hub, RoomFull, ice_servers
from app.services.room_hub import hub as live_hub
from tests.conftest import login
from tests.test_roles import H, _sec_a, as_user


class FakeWs:
    def __init__(self):
        self.sent, self.closed = [], False

    def send(self, data):
        self.sent.append(json.loads(data))

    def close(self, *a):
        self.closed = True

    def kinds(self):
        return [m["type"] for m in self.sent]


def _join(hub, room, name, role="student", max_peers=5):
    ws = FakeWs()
    return ws, hub.join(room, ws, name=name, role=role, user_id=name, max_peers=max_peers, ice_servers=[])


def test_ice_servers_mixes_static_list_with_time_limited_turn_credentials():
    """ICE_SERVERS empty was the real bug behind calls with no video/audio at all: with nothing configured,
    WebRTC can only connect when both sides are reachable with no NAT in the way, which is almost never true
    across the open internet. A TURN relay (coturn --use-auth-secret) fixes that; its credential must be
    derived per call from the shared secret, not a permanent pair shipped to every browser."""
    bare = {"ICE_SERVERS": [{"urls": "stun:stun.example.com:3478"}], "TURN_SECRET": "", "TURN_URLS": []}
    assert ice_servers(bare) == [{"urls": "stun:stun.example.com:3478"}]

    with_turn = {"ICE_SERVERS": [{"urls": "stun:stun.example.com:3478"}], "TURN_SECRET": "shh",
                "TURN_URLS": ["turn:turn.example.com:3478"]}
    servers = ice_servers(with_turn)
    assert servers[0] == {"urls": "stun:stun.example.com:3478"}
    assert len(servers) == 2
    turn = servers[1]
    assert turn["urls"] == "turn:turn.example.com:3478"
    expected = base64.b64encode(hmac.new(b"shh", turn["username"].encode(), hashlib.sha1).digest()).decode()
    assert turn["credential"] == expected
    assert int(turn["username"]) > time.time()  # a future expiry, not a permanent credential


def test_hub_announces_peers_relays_only_inside_the_room_and_enforces_capacity():
    hub = Hub()
    ws_a, a = _join(hub, "r1", "Ana", "host")
    ws_b, b = _join(hub, "r1", "Beto")
    ws_x, x = _join(hub, "r2", "Xavi")
    assert ws_b.sent[0]["type"] == "welcome" and [p["name"] for p in ws_b.sent[0]["peers"]] == ["Ana"]
    assert ws_a.kinds() == ["welcome", "peer-joined"]

    hub.handle("r1", b, json.dumps({"type": "signal", "to": a.id, "data": {"sdp": "x"}}))
    assert ws_a.sent[-1] == {"type": "signal", "from": b.id, "data": {"sdp": "x"}}
    hub.handle("r1", b, json.dumps({"type": "signal", "to": x.id, "data": {"sdp": "leak"}}))  # other room
    assert "signal" not in ws_x.kinds()

    hub.handle("r1", b, json.dumps({"type": "state", "mic": True, "hand": True, "bogus": 1}))
    assert ws_a.sent[-1]["hand"] is True and ws_a.sent[-1]["mic"] is True
    hub.handle("r1", b, "not json")
    hub.handle("r1", b, json.dumps({"type": "nope"}))

    with pytest.raises(RoomFull):
        for i in range(5):
            _join(hub, "r1", f"P{i}", max_peers=4)
    hub.leave("r1", b)
    assert ws_a.sent[-1] == {"type": "peer-left", "id": b.id}


def test_hub_chat_is_limited_and_only_the_host_can_end_the_room():
    hub = Hub()
    ws_h, host = _join(hub, "r", "Prof", "host")
    ws_s, student = _join(hub, "r", "Ana")
    for i in range(12):
        hub.handle("r", student, json.dumps({"type": "chat", "text": f"hola {i}"}))
    assert ws_h.kinds().count("chat") == 8  # rate limited
    hub.handle("r", student, json.dumps({"type": "chat", "text": "   "}))
    assert ws_h.kinds().count("chat") == 8

    assert hub.handle("r", student, json.dumps({"type": "end"})) is True and not ws_h.closed
    assert hub.handle("r", host, json.dumps({"type": "end"})) is False
    assert "ended" in ws_s.kinds() and ws_s.closed and hub.count("r") == 0


def _live_room(client, section, csrf):
    return client.post(f"/api/v1/sections/{section.id}/meetings/now", headers={H: csrf}).get_json()


def test_starting_a_room_notifies_students_and_lists_it_as_live(client, world):
    section = _sec_a(world)
    prof = login(client, "palfa1@up.edu.co")
    room = _live_room(client, section, prof)
    assert room["joinUrl"] == f"/sala/{room['id']}"

    ana, _ = as_user(client, "anae1@up.edu.co")
    note = db.session.scalar(select(Notification).where(Notification.title.like("En vivo:%")))
    assert note.link == room["joinUrl"] and "inició la clase en vivo" in note.body

    live = ana.get("/api/v1/me/live").get_json()
    assert [m["id"] for m in live] == [room["id"]] and live[0]["isHost"] is False
    assert [m["isHost"] for m in client.get("/api/v1/me/live").get_json()] == [True]
    beto, _ = as_user(client, "caroe1@up.edu.co")  # enrolled elsewhere
    assert beto.get("/api/v1/me/live").get_json() == []


def test_room_info_is_for_the_group_only_and_respects_the_window(client, world):
    section = _sec_a(world)
    prof = login(client, "palfa1@up.edu.co")
    room = _live_room(client, section, prof)

    info = client.get(f"/api/v1/meetings/{room['id']}").get_json()
    assert info["role"] == "host" and info["canJoin"] and info["reason"] is None and info["subject"]
    ana, _ = as_user(client, "anae1@up.edu.co")
    assert ana.get(f"/api/v1/meetings/{room['id']}").get_json()["role"] == "student"
    caro, _ = as_user(client, "caroe1@up.edu.co")  # other group: no access
    assert caro.get(f"/api/v1/meetings/{room['id']}").status_code == 403
    assert client.application.test_client().get(f"/api/v1/meetings/{room['id']}").status_code == 401

    meeting = db.session.get(Meeting, room["id"])
    meeting.starts_at = now() + timedelta(minutes=30)  # students enter 15 min early, the host 60
    db.session.commit()
    assert ana.get(f"/api/v1/meetings/{room['id']}").get_json()["reason"] == "not_open_yet"
    assert client.get(f"/api/v1/meetings/{room['id']}").get_json()["canJoin"] is True
    meeting.starts_at = now() - timedelta(hours=4)
    db.session.commit()
    assert ana.get(f"/api/v1/meetings/{room['id']}").get_json()["reason"] == "ended"
    assert ana.get("/api/v1/me/live").get_json() == []
    meeting.starts_at = now()
    db.session.commit()
    client.post(f"/api/v1/meetings/{room['id']}/cancel", headers={H: prof})
    assert ana.get(f"/api/v1/meetings/{room['id']}").get_json()["reason"] == "cancelled"


def test_cancelling_from_the_section_page_also_disconnects_whoever_is_live(client, world):
    """A professor who cancels from the course page (instead of the in-room 'end' button) must still
    kick anyone already connected — cancelling is definitive either way, not just closed to new joins."""
    section = _sec_a(world)
    prof = login(client, "palfa1@up.edu.co")
    room = _live_room(client, section, prof)

    ws_host, host_peer = _join(live_hub, room["id"], "Pedro", "host")
    ws_student, _ = _join(live_hub, room["id"], "Ana")
    assert live_hub.count(room["id"]) == 2

    client.post(f"/api/v1/meetings/{room['id']}/cancel", headers={H: prof})

    assert live_hub.count(room["id"]) == 0
    assert "ended" in ws_host.kinds() and ws_host.closed
    assert "ended" in ws_student.kinds() and ws_student.closed


def test_guest_invite_link_lets_in_people_without_an_account_and_can_be_revoked(client, world):
    section = _sec_a(world)
    prof = login(client, "palfa1@up.edu.co")
    room = _live_room(client, section, prof)

    ana, ana_csrf = as_user(client, "anae1@up.edu.co")  # a student cannot create links
    assert ana.post(f"/api/v1/meetings/{room['id']}/invite", headers={H: ana_csrf}).status_code == 403

    prof_client = client.application.test_client()
    prof = login(prof_client, "palfa1@up.edu.co")
    made = prof_client.post(f"/api/v1/meetings/{room['id']}/invite", headers={H: prof})
    assert made.status_code == 200
    url = made.get_json()["url"]
    token = url.rsplit("/", 1)[1]
    assert "/sala/invitado/" in url and len(token) >= 30
    assert prof_client.post(f"/api/v1/meetings/{room['id']}/invite", headers={H: prof}).get_json()["url"] == url  # reused

    stranger = client.application.test_client()  # no session at all
    info = stranger.get(f"/api/v1/guest/rooms/{token}").get_json()
    assert info["canJoin"] is True and info["role"] == "guest" and info["title"] == room["title"]
    assert "sectionId" not in info and "id" not in info  # nothing about the group leaks
    assert stranger.get("/api/v1/guest/rooms/not-a-real-token").status_code == 404

    prof_client.delete(f"/api/v1/meetings/{room['id']}/invite", headers={H: prof})
    assert stranger.get(f"/api/v1/guest/rooms/{token}").status_code == 404

    token2 = prof_client.post(f"/api/v1/meetings/{room['id']}/invite", headers={H: prof}).get_json()["url"].rsplit("/", 1)[1]
    assert token2 != token  # a revoked link never comes back
    prof_client.post(f"/api/v1/meetings/{room['id']}/cancel", headers={H: prof})
    assert stranger.get(f"/api/v1/guest/rooms/{token2}").get_json()["reason"] == "cancelled"


def test_guest_link_follows_the_students_window_and_only_exists_for_integrated_rooms(client, world):
    section = _sec_a(world)
    prof = login(client, "palfa1@up.edu.co")
    room = _live_room(client, section, prof)
    token = client.post(f"/api/v1/meetings/{room['id']}/invite", headers={H: prof}).get_json()["url"].rsplit("/", 1)[1]
    stranger = client.application.test_client()

    meeting = db.session.get(Meeting, room["id"])
    meeting.starts_at = now() + timedelta(minutes=30)  # guests wait like students: 15 minutes before
    db.session.commit()
    assert stranger.get(f"/api/v1/guest/rooms/{token}").get_json()["reason"] == "not_open_yet"
    meeting.starts_at = now() - timedelta(hours=4)
    db.session.commit()
    assert stranger.get(f"/api/v1/guest/rooms/{token}").get_json()["reason"] == "ended"

    link = client.post(f"/api/v1/sections/{section.id}/meetings", headers={H: prof}, json={
        "title": "Externa", "startsAt": (now() + timedelta(days=1)).isoformat(), "durationMinutes": 30,
        "mode": "enlace", "joinUrl": "https://example.com/x"}).get_json()
    assert client.post(f"/api/v1/meetings/{link['id']}/invite", headers={H: prof}).status_code == 422


def test_guest_names_are_cleaned_and_guests_cannot_end_the_room():
    from app.services.room_service import guest_display_name
    assert guest_display_name("  Juan   Pérez ") == "Juan Pérez (invitado)"
    assert guest_display_name("A") is None and guest_display_name("") is None and guest_display_name(None) is None
    assert guest_display_name("x\u0000y‮z" * 40).endswith("(invitado)") and len(guest_display_name("a" * 200)) <= 60 + len(" (invitado)")

    hub = Hub()
    ws_h, _host = _join(hub, "r", "Prof", "host")
    ws_g, guest = _join(hub, "r", "Juan (invitado)", "guest")
    assert hub.handle("r", guest, json.dumps({"type": "end"})) is True and not ws_h.closed
