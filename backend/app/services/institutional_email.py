"""Institutional email addresses.

UniHub only accepts addresses under a configured university domain. The
rector's address is set by hand when the institution is configured; everyone
else receives one generated from their name:

    initials of the given names + first surname + initial of the second
    surname + the smallest free number, lowercase and without accents.

    Alejandro Junior · Navarro · Viloria @ cul.edu.co → ajnavarrov1@cul.edu.co
    (ajnavarrov2@… if that one is taken, and so on)

Allocation is deterministic (smallest free number) and collision-safe: the
users.email unique constraint is the final arbiter, and the allocator retries
with the next number inside a savepoint if a concurrent insert wins the race.
"""
from __future__ import annotations

import re
import unicodedata
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..core.errors import ApiError
from ..extensions import db
from ..models import University, User

# Personal providers named explicitly in error messages.
PERSONAL_PROVIDERS = {
    "gmail.com",
    "googlemail.com",
    "hotmail.com",
    "hotmail.es",
    "outlook.com",
    "outlook.es",
    "live.com",
    "msn.com",
    "yahoo.com",
    "yahoo.es",
    "icloud.com",
    "me.com",
    "aol.com",
    "proton.me",
    "protonmail.com",
}

# Words that are not part of the surname "core" in Spanish names.
_PARTICLES = {"de", "del", "la", "las", "los", "y", "san", "da", "do", "dos", "van", "von"}
_EMAIL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?@([a-z0-9-]+(?:\.[a-z0-9-]+)+)$")


def _ascii_words(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text or "")
    plain = "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()
    plain = plain.replace("ñ", "n")
    return re.findall(r"[a-z]+", plain)


def local_part_base(given_names: str, first_surname: str, second_surname: str | None) -> str:
    """'Alejandro Junior', 'Navarro', 'Viloria' → 'ajnavarrov'."""
    initials = "".join(w[0] for w in _ascii_words(given_names) if w not in _PARTICLES)
    surname = "".join(_ascii_words(first_surname))
    second = [w for w in _ascii_words(second_surname or "") if w not in _PARTICLES]
    base = f"{initials}{surname}{second[0][0] if second else ''}"
    if not base:
        raise ApiError("invalid_name", "El nombre no permite generar un correo institucional.", 422)
    return base[:40]


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def university_for_email(email: str) -> University:
    """Validates an address and returns the university that owns its domain."""
    normalized = normalize_email(email)
    match = _EMAIL_RE.match(normalized)
    if not match:
        raise ApiError("invalid_email", "Escribe un correo completo, por ejemplo nombre@universidad.edu.co.", 422)
    domain = match.group(1)
    university = db.session.scalar(select(University).where(University.email_domain == domain))
    if university:
        return university
    if domain in PERSONAL_PROVIDERS:
        raise ApiError(
            "personal_email",
            "UniHub solo acepta correos institucionales. Usa el correo que te asignó tu universidad.",
            422,
        )
    raise ApiError(
        "unknown_domain",
        "Ese dominio no pertenece a una universidad configurada en UniHub. Usa tu correo institucional.",
        422,
    )


def _taken_numbers(base: str, domain: str) -> set[int]:
    pattern = re.compile(rf"^{re.escape(base)}(\d+)@{re.escape(domain)}$")
    rows = db.session.scalars(select(User.email).where(User.email.like(f"{base}%@{domain}")))
    return {int(m.group(1)) for email in rows if (m := pattern.match(email))}


def allocate_email(university: University, given_names: str, first_surname: str, second_surname: str | None) -> str:
    """Smallest free address for this person. Does not insert anything."""
    base = local_part_base(given_names, first_surname, second_surname)
    taken = _taken_numbers(base, university.email_domain)
    number = 1
    while number in taken:
        number += 1
    return f"{base}{number}@{university.email_domain}"


def create_user_with_institutional_email(university: University, profile_id: uuid.UUID, given_names: str,
                                         first_surname: str, second_surname: str | None, attempts: int = 20) -> User:
    """Inserts the user with a unique address, retrying if a concurrent insert takes it."""
    for _ in range(attempts):
        email = allocate_email(university, given_names, first_surname, second_surname)
        try:
            with db.session.begin_nested():
                user = User(university_id=university.id, profile_id=profile_id, email=email, status="pending")
                db.session.add(user)
            return user
        except IntegrityError:
            continue
    raise ApiError("email_allocation_failed", "No fue posible asignar un correo institucional único.", 409)
