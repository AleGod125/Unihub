"""Institutional indicators for the university, a faculty or a program."""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..services import faculty_service, metrics_service, program_service
from ..services.periods import previous_period
from ._helpers import requested_period

bp = Blueprint("metrics", __name__)


@bp.get("/overview")
@require_permission("metrics.university")
def university_overview():
    principal = current_principal()
    period = requested_period()
    unit = metrics_service.Unit(principal.user.university_id)
    return jsonify({**metrics_service.overview(unit, period), "evolution": metrics_service.evolution(unit, period)})


@bp.get("/faculties/<uuid:faculty_id>")
@require_permission("metrics.faculty")
def faculty_overview(faculty_id: uuid.UUID):
    principal = current_principal()
    faculty = faculty_service.get_faculty(principal, faculty_id)
    period = requested_period()
    unit = metrics_service.Unit(faculty.university_id, faculty_id=faculty.id)
    prev = previous_period(period)
    return jsonify(
        {
            "faculty": faculty_service.faculty_summary(faculty, period, prev),
            **metrics_service.overview(unit, period),
            "evolution": metrics_service.evolution(unit, period),
            "programs": [program_service.program_summary(p, period, prev) for p in faculty.programs],
        }
    )


@bp.get("/programs/<uuid:program_id>")
@require_permission("metrics.program")
def program_overview(program_id: uuid.UUID):
    principal = current_principal()
    program = program_service.get_program(principal, program_id)
    period = requested_period()
    unit = metrics_service.Unit(program.faculty.university_id, program_id=program.id)
    prev = previous_period(period)
    return jsonify(
        {
            "program": program_service.program_summary(program, period, prev),
            **metrics_service.overview(unit, period),
            "evolution": metrics_service.evolution(unit, period),
        }
    )
