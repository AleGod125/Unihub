"""Password and activation-code hashing and policy."""
from __future__ import annotations

import re
import secrets

from werkzeug.security import check_password_hash, generate_password_hash

from ..core.errors import ApiError

MIN_PASSWORD_LENGTH = 10
# No 0/O or 1/I/L so codes can be read aloud or copied by hand.
_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def hash_secret(value: str) -> str:
    return generate_password_hash(value, method="scrypt")


def verify_secret(hashed: str | None, value: str) -> bool:
    return bool(hashed) and check_password_hash(hashed, value)


def check_password_policy(password: str, email: str) -> None:
    problems = []
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append(f"al menos {MIN_PASSWORD_LENGTH} caracteres")
    if not re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]", password) or not re.search(r"\d", password):
        problems.append("letras y números")
    if email.split("@")[0].lower() in password.lower():
        problems.append("no incluir tu usuario del correo")
    if problems:
        raise ApiError(
            "weak_password",
            "La contraseña debe tener " + ", ".join(problems) + ".",
            422,
        )


def new_activation_code() -> str:
    raw = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def normalize_activation_code(code: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", code or "").upper()
    return f"{cleaned[:4]}-{cleaned[4:]}" if len(cleaned) == 8 else cleaned
