"""The student's report card."""
from __future__ import annotations

from flask import Blueprint, jsonify

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..services import grade_report_service
from ._helpers import optional_uuid

bp = Blueprint("grades", __name__)


@bp.get("/me/grades")
@require_permission("coursework.self")
def my_grades():
    return jsonify(grade_report_service.report(current_principal(), optional_uuid("periodId")))
