"""Sign-in rules: identify an address, first-time activation, password login."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import select

from ..auth.passwords import (
    check_password_policy,
    hash_secret,
    new_activation_code,
    normalize_activation_code,
    verify_secret,
)
from ..core.errors import ApiError
from ..extensions import db
from ..models import User
from .institutional_email import normalize_email, university_for_email

GENERIC_LOGIN_ERROR = "Correo o contraseña incorrectos."
GENERIC_ACTIVATION_ERROR = "No pudimos activar la cuenta. Revisa el correo y el código de activación."
# Verified against when the account does not exist, so response time does not
# reveal which addresses are registered.
_DUMMY_HASH = hash_secret("unihub-timing-equalizer")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _find_user(email: str) -> User | None:
    university_for_email(email)  # domain must be institutional before anything else
    return db.session.scalar(select(User).where(User.email == normalize_email(email)))


def identify(email: str) -> dict:
    """Tells the client which step comes next.

    Pending accounts go to activation; anything else (active, disabled or
    unknown) goes to the password step, so the API does not reveal which
    institutional addresses exist.
    """
    user = _find_user(email)
    if user and user.status == "pending":
        return {"next": "activate", "activationCodeRequired": current_app.config["ACTIVATION_CODE_REQUIRED"]}
    return {"next": "password"}


def _check_lock(user: User) -> None:
    if user.locked_until and user.locked_until > _now():
        minutes = max(1, int((user.locked_until - _now()).total_seconds() // 60) + 1)
        raise ApiError("account_locked", f"Demasiados intentos fallidos. Inténtalo de nuevo en {minutes} minutos.", 429)


def _register_failure(user: User) -> None:
    user.failed_attempts = (user.failed_attempts or 0) + 1
    if user.failed_attempts >= current_app.config["MAX_FAILED_LOGINS"]:
        user.locked_until = _now() + timedelta(minutes=current_app.config["LOCKOUT_MINUTES"])
        user.failed_attempts = 0
    db.session.commit()


def activate(email: str, password: str, activation_code: str | None) -> User:
    """First sign-in: the person chooses their password and the account becomes active."""
    user = _find_user(email)
    if not user or user.status != "pending":
        raise ApiError("activation_failed", GENERIC_ACTIVATION_ERROR, 400)
    _check_lock(user)

    if current_app.config["ACTIVATION_CODE_REQUIRED"]:
        expired = user.activation_expires_at is None or user.activation_expires_at <= _now()
        if expired or not verify_secret(user.activation_code_hash, normalize_activation_code(activation_code or "")):
            _register_failure(user)
            raise ApiError("activation_failed", GENERIC_ACTIVATION_ERROR, 400)

    check_password_policy(password, user.email)
    user.password_hash = hash_secret(password)
    user.status = "active"
    user.activation_code_hash = None
    user.activation_expires_at = None
    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = _now()
    return user


def login(email: str, password: str) -> User:
    user = _find_user(email)
    if not user or user.status != "active":
        verify_secret(_DUMMY_HASH, password)
        raise ApiError("invalid_credentials", GENERIC_LOGIN_ERROR, 401)
    _check_lock(user)
    if not verify_secret(user.password_hash, password):
        _register_failure(user)
        raise ApiError("invalid_credentials", GENERIC_LOGIN_ERROR, 401)
    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = _now()
    return user


def issue_activation_code(user: User) -> str:
    """New one-time code for a pending account (returned once, stored hashed)."""
    if user.status == "active":
        raise ApiError("already_active", "La cuenta ya está activa.", 409)
    if user.status == "disabled":
        raise ApiError("account_disabled", "La cuenta está deshabilitada; habilítala antes de emitir un código.", 409)
    code = new_activation_code()
    user.activation_code_hash = hash_secret(code)
    user.activation_expires_at = _now() + timedelta(days=current_app.config["ACTIVATION_CODE_TTL_DAYS"])
    user.status = "pending"
    return code
