import uuid

from flask import Blueprint, jsonify, request

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..extensions import db
from ..schemas.requests import TuitionUpdate
from ..services import finance_service
from ._helpers import json_body, optional_uuid, requested_period

bp = Blueprint("finance", __name__)

CHARGE_STATUSES = {"pendiente", "parcial", "pagado"}


@bp.get("/overview")
@require_permission("finance.read")
def overview():
    return jsonify(finance_service.overview(current_principal(), requested_period()))


@bp.get("/charges")
@require_permission("finance.read")
def list_charges():
    status = request.args.get("status") or None
    if status and status not in CHARGE_STATUSES:
        raise ApiError("invalid_request", "Estado de factura no válido.", 422)
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("perPage", 25, type=int)))
    return jsonify(
        finance_service.list_charges(
            current_principal(),
            requested_period(),
            faculty_id=optional_uuid("facultyId"),
            program_id=optional_uuid("programId"),
            status=status,
            query=request.args.get("q"),
            page=page,
            per_page=per_page,
        )
    )


@bp.get("/programs/<uuid:program_id>/tuition")
@require_permission("finance.manage")
def get_tuition(program_id: uuid.UUID):
    period = requested_period()
    amount = finance_service.get_tuition(current_principal().user.university_id, program_id, period)
    return jsonify({"programId": str(program_id), "period": period.code, "amount": amount})


@bp.put("/programs/<uuid:program_id>/tuition")
@require_permission("finance.manage")
def update_tuition(program_id: uuid.UUID):
    body = TuitionUpdate.model_validate(json_body())
    period = requested_period()
    amount = finance_service.set_tuition(current_principal().user.university_id, program_id, period, body.amount)
    db.session.commit()
    return jsonify({"programId": str(program_id), "period": period.code, "amount": amount})
