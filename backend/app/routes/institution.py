from flask import Blueprint, jsonify
from sqlalchemy import select

from ..auth.decorators import login_required, require_permission
from ..auth.sessions import current_principal
from ..extensions import db
from ..models import AcademicPeriod, StudentPeriodRecord
from ..schemas.requests import PeriodCreate, PeriodUpdate
from ..services import periods as period_service
from ..services.common import audit
from ._helpers import json_body

bp = Blueprint("institution", __name__)


def _period_dict(p: AcademicPeriod, with_data: set) -> dict:
    return {
        "id": str(p.id),
        "code": p.code,
        "startsOn": p.starts_on.isoformat(),
        "endsOn": p.ends_on.isoformat(),
        "isCurrent": p.is_current,
        "hasData": p.id in with_data,
        "enrollmentOpen": p.enrollment_open,
    }


@bp.get("/periods")
@login_required
def periods():
    rows = period_service.list_periods(current_principal().user.university_id)
    with_data = set(db.session.scalars(select(StudentPeriodRecord.period_id).distinct()))
    return jsonify([_period_dict(p, with_data) for p in rows])


@bp.post("/periods")
@require_permission("periods.manage")
def create_period():
    body = PeriodCreate.model_validate(json_body())
    principal = current_principal()
    period = period_service.create_period(principal.user.university_id, body.code)
    audit(principal, "period.created", "academic_period", period.id, {"code": period.code})
    db.session.commit()
    return jsonify(_period_dict(period, set())), 201


@bp.patch("/periods/<code>")
@require_permission("periods.manage")
def update_period(code: str):
    body = PeriodUpdate.model_validate(json_body())
    principal = current_principal()
    period = period_service.set_enrollment_open(principal.user.university_id, code, body.enrollment_open)
    audit(principal, "period.enrollment", "academic_period", period.id, {"open": body.enrollment_open})
    db.session.commit()
    return jsonify(_period_dict(period, set()))
