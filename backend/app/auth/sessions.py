"""Cookie sessions with server-side state and CSRF protection.

The session cookie is HttpOnly and only carries a random token; the database
stores its SHA-256 hash, so a leaked database cannot be replayed as sessions.
Mutating requests from a signed-in browser must echo the CSRF token (cookie
readable by the frontend) in the X-CSRF-Token header.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from flask import Flask, Response, current_app, g, request
from sqlalchemy import select

from ..core.errors import ApiError, Unauthorized
from ..extensions import db
from ..models import User, UserSession
from .principal import Principal

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(user: User, response: Response, impersonator_user_id=None) -> None:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    ttl = timedelta(hours=current_app.config["SESSION_TTL_HOURS"])
    db.session.add(
        UserSession(
            user_id=user.id,
            token_hash=_hash(token),
            csrf_token=csrf,
            expires_at=datetime.now(timezone.utc) + ttl,
            ip_address=request.remote_addr,
            user_agent=(request.user_agent.string or "")[:255],
            impersonator_user_id=impersonator_user_id,
        )
    )
    secure = current_app.config["SESSION_COOKIE_SECURE"]
    max_age = int(ttl.total_seconds())
    response.set_cookie(
        current_app.config["SESSION_COOKIE_NAME"], token, max_age=max_age, httponly=True, secure=secure, samesite="Lax", path="/api"
    )
    response.set_cookie(
        current_app.config["CSRF_COOKIE_NAME"], csrf, max_age=max_age, httponly=False, secure=secure, samesite="Lax", path="/"
    )


def end_session(response: Response) -> None:
    session: UserSession | None = g.get("user_session")
    if session:
        session.revoked_at = datetime.now(timezone.utc)
    response.delete_cookie(current_app.config["SESSION_COOKIE_NAME"], path="/api")
    response.delete_cookie(current_app.config["CSRF_COOKIE_NAME"], path="/")


def current_principal() -> Principal:
    principal: Principal | None = g.get("principal")
    if principal is None:
        raise Unauthorized()
    return principal


def register_session_loader(app: Flask) -> None:
    @app.before_request
    def load_session() -> None:
        g.principal = None
        g.user_session = None
        token = request.cookies.get(app.config["SESSION_COOKIE_NAME"])
        if not token:
            return
        session = db.session.scalar(select(UserSession).where(UserSession.token_hash == _hash(token)))
        now = datetime.now(timezone.utc)
        if not session or session.revoked_at or session.expires_at <= now or session.user.status != "active":
            return
        if request.method in UNSAFE_METHODS:
            sent = request.headers.get(app.config["CSRF_HEADER_NAME"], "")
            if not hmac.compare_digest(sent, session.csrf_token):
                raise ApiError("csrf_failed", "La solicitud no pudo verificarse. Recarga la página e inténtalo de nuevo.", 403)
        g.user_session = session
        g.principal = Principal.for_user(session.user)
