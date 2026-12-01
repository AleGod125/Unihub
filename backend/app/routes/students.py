from flask import Blueprint, jsonify, request

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..services import student_service
from ._helpers import optional_uuid

bp = Blueprint("students", __name__)

STATUSES = {"activo", "retirado", "graduado", "aplazado"}


@bp.get("")
@require_permission("students.read")
def list_students():
    status = request.args.get("status") or None
    if status and status not in STATUSES:
        raise ApiError("invalid_request", "Estado de estudiante no válido.", 422)
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("perPage", 25, type=int)))
    return jsonify(
        student_service.list_students(
            current_principal(),
            faculty_id=optional_uuid("facultyId"),
            program_id=optional_uuid("programId"),
            status=status,
            query=request.args.get("q"),
            page=page,
            per_page=per_page,
        )
    )
