"""Short codes for faculties and programs, generated automatically.

Nobody types a code: it is derived from the name's significant words (accents
and generic words like "Facultad de" stripped out), then disambiguated with
the smallest free numeric suffix in its scope — the same pattern already used
for subject codes (see program_service._next_subject_code) and institutional
emails.
"""
from __future__ import annotations

import re
import unicodedata
import uuid

from sqlalchemy import select

from ..extensions import db
from ..models import Faculty, Program

_GENERIC_LEADING_WORDS = {"facultad", "programa"}
_STOPWORDS = {"de", "del", "la", "las", "los", "y", "en"}
MAX_CODE_LENGTH = 10


def _words(name: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", name or "")
    plain = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.findall(r"[A-Za-z]+", plain)


def _base_code(name: str) -> str:
    words = _words(name)
    if words and words[0].lower() in _GENERIC_LEADING_WORDS and len(words) > 1:
        words = words[1:]
    significant = [w for w in words if w.lower() not in _STOPWORDS] or words or ["PROGRAMA"]
    if len(significant) == 1:
        base = significant[0][:3].upper()
    else:
        base = "".join(w[0] for w in significant[:5]).upper()
    return (base or "GEN")[:MAX_CODE_LENGTH]


def _disambiguate(base: str, taken: set[str]) -> str:
    """The base code, or the base plus the smallest free numeric suffix."""
    if base not in taken:
        return base
    number = 2
    while True:
        suffix = str(number)
        candidate = f"{base[: MAX_CODE_LENGTH - len(suffix)]}{suffix}"
        if candidate not in taken:
            return candidate
        number += 1


def unique_faculty_code(university_id: uuid.UUID, name: str) -> str:
    taken = set(db.session.scalars(select(Faculty.code).where(Faculty.university_id == university_id)))
    return _disambiguate(_base_code(name), taken)


def unique_program_code(faculty_id: uuid.UUID, name: str) -> str:
    taken = set(db.session.scalars(select(Program.code).where(Program.faculty_id == faculty_id)))
    return _disambiguate(_base_code(name), taken)
