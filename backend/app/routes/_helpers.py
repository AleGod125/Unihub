from __future__ import annotations

import uuid

from flask import request

from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..models import AcademicPeriod
from ..services.periods import resolve_period


def requested_period() -> AcademicPeriod:
    return resolve_period(current_principal().user.university_id, request.args.get("period"))


def optional_uuid(name: str) -> uuid.UUID | None:
    value = request.args.get(name)
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError as err:
        raise ApiError("invalid_request", f"El parámetro {name} no es válido.", 422) from err


def json_body() -> dict:
    return request.get_json(silent=True) or {}
