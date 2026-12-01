from flask import Blueprint, jsonify

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..services import performance_service
from ._helpers import requested_period

bp = Blueprint("performance", __name__)


@bp.get("/deans")
@require_permission("performance.read")
def deans():
    return jsonify(performance_service.deans(current_principal(), requested_period()))


@bp.get("/directors")
@require_permission("performance.read")
def directors():
    return jsonify(performance_service.directors(current_principal(), requested_period()))


@bp.get("/professors")
@require_permission("performance.read", "professors.read")
def professors():
    return jsonify(performance_service.professors(current_principal(), requested_period()))
