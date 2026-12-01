"""In-memory registry of video rooms: who is in which room, and relaying signaling between them.

Audio and video travel peer to peer (WebRTC mesh); this hub only carries the small JSON messages peers need
to find each other (SDP offers/answers, ICE candidates) plus presence, hand raises and chat.

shortcut: one process holds all rooms and a mesh is comfortable up to ~8 cameras; for several API hosts or
classes of 30+, move to a shared bus (Redis) and an SFU (LiveKit/mediasoup) behind the same protocol.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import threading
import time
import uuid
from dataclasses import dataclass, field

MAX_MESSAGE_BYTES = 64 * 1024
CHAT_MAX = 1000
CHAT_PER_10S = 8
TURN_CREDENTIAL_TTL = 24 * 3600


def ice_servers(config) -> list[dict]:
    """Static STUN/TURN entries from ICE_SERVERS, plus a TURN credential good for this one connection
    if a shared-secret TURN server (coturn --use-auth-secret) is configured: time-limited instead of a
    permanent username/password baked into every client.
    """
    servers = list(config.get("ICE_SERVERS") or [])
    secret, urls = config.get("TURN_SECRET"), config.get("TURN_URLS")
    if secret and urls:
        username = f"{int(time.time()) + TURN_CREDENTIAL_TTL}"
        credential = base64.b64encode(hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()).decode()
        servers += [{"urls": u, "username": username, "credential": credential} for u in urls]
    return servers


@dataclass
class Peer:
    id: str
    ws: object
    name: str
    role: str
    user_id: str
    mic: bool = False
    cam: bool = False
    hand: bool = False
    sharing: bool = False
    chat_times: list = field(default_factory=list)

    def public(self) -> dict:
        return {"id": self.id, "name": self.name, "role": self.role, "userId": self.user_id,
                "mic": self.mic, "cam": self.cam, "hand": self.hand, "sharing": self.sharing}


class RoomFull(Exception):
    pass


class Hub:
    def __init__(self) -> None:
        self._rooms: dict[str, dict[str, Peer]] = {}
        self._lock = threading.RLock()

    def join(self, room: str, ws, *, name: str, role: str, user_id: str, max_peers: int, ice_servers: list) -> Peer:
        with self._lock:
            peers = self._rooms.setdefault(room, {})
            if len(peers) >= max_peers:
                raise RoomFull()
            peer = Peer(uuid.uuid4().hex[:12], ws, name, role, user_id)
            others = [p.public() for p in peers.values()]
            peers[peer.id] = peer
        self._send(peer, {"type": "welcome", "you": peer.public(), "peers": others, "iceServers": ice_servers})
        self._broadcast(room, {"type": "peer-joined", "peer": peer.public()}, skip=peer.id)
        return peer

    def leave(self, room: str, peer: Peer) -> None:
        with self._lock:
            peers = self._rooms.get(room, {})
            if peers.pop(peer.id, None) is None:
                return
            if not peers:
                self._rooms.pop(room, None)
        self._broadcast(room, {"type": "peer-left", "id": peer.id})

    def count(self, room: str) -> int:
        return len(self._rooms.get(room, {}))

    def handle(self, room: str, peer: Peer, raw: str | bytes) -> bool:
        """Process one client message. Returns False when the room was ended and this socket should close."""
        if len(raw) > MAX_MESSAGE_BYTES:
            return True
        try:
            msg = json.loads(raw)
        except ValueError:
            return True
        kind = msg.get("type") if isinstance(msg, dict) else None
        if kind == "signal":
            # Only a peer in this same room can be reached, so ids from other rooms are useless.
            target = self._rooms.get(room, {}).get(str(msg.get("to")))
            if target and target is not peer and isinstance(msg.get("data"), dict):
                self._send(target, {"type": "signal", "from": peer.id, "data": msg["data"]})
        elif kind == "state":
            for key in ("mic", "cam", "hand", "sharing"):
                if isinstance(msg.get(key), bool):
                    setattr(peer, key, msg[key])
            self._broadcast(room, {"type": "state", "id": peer.id, "mic": peer.mic, "cam": peer.cam,
                                   "hand": peer.hand, "sharing": peer.sharing}, skip=peer.id)
        elif kind == "chat":
            text = str(msg.get("text", "")).strip()[:CHAT_MAX]
            stamp = time.monotonic()
            peer.chat_times = [t for t in peer.chat_times if stamp - t < 10]
            if text and len(peer.chat_times) < CHAT_PER_10S:
                peer.chat_times.append(stamp)
                self._broadcast(room, {"type": "chat", "from": peer.id, "name": peer.name, "text": text,
                                       "at": time.strftime("%H:%M")})
        elif kind == "end" and peer.role == "host":
            self.end(room)
            return False
        elif kind == "ping":
            self._send(peer, {"type": "pong"})
        return True

    def end(self, room: str) -> None:
        with self._lock:
            peers = list(self._rooms.pop(room, {}).values())
        for p in peers:
            self._send(p, {"type": "ended"})
            try:
                p.ws.close()
            except Exception:  # noqa: BLE001 - the socket may already be gone
                pass

    def _broadcast(self, room: str, message: dict, skip: str | None = None) -> None:
        for p in list(self._rooms.get(room, {}).values()):
            if p.id != skip:
                self._send(p, message)

    @staticmethod
    def _send(peer: Peer, message: dict) -> None:
        try:
            peer.ws.send(json.dumps(message))
        except Exception:  # noqa: BLE001 - a dead socket is cleaned up by its own receive loop
            pass


hub = Hub()
