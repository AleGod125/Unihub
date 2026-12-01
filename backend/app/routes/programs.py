from __future__ import annotations

import uuid

from flask import Blueprint, jsonify

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..extensions import db
from ..schemas.requests import CurriculumEntryCreate, DirectorAssignment
from ..services import program_service
from ..services.periods import previous_period
from ._helpers import json_body, optional_uuid, requested_period

bp = Blueprint("programs", __name__)

# Creating a program happens from its faculty (POST /faculties/<id>/programs),
# which always knows the faculty; see routes/faculties.py.


@bp.get("")
@require_permission("programs.read")
def list_programs():
    return jsonify(program_service.list_programs(current_principal(), requested_period(), optional_uuid("facultyId")))


@bp.get("/<uuid:program_id>")
@require_permission("programs.read")
def get_program(program_id: uuid.UUID):
    program = program_service.get_program(current_principal(), program_id)
    period = requested_period()
    return jsonify(program_service.program_summary(program, period, previous_period(period)))


@bp.get("/<uuid:program_id>/curriculum")
@require_permission("curriculum.read")
def get_curriculum(program_id: uuid.UUID):
    program = program_service.get_program(current_principal(), program_id)
    return jsonify(program_service.curriculum(program))


@bp.get("/<uuid:program_id>/curriculum/<uuid:subject_id>/overview")
@require_permission("curriculum.read")
def get_subject_overview(program_id: uuid.UUID, subject_id: uuid.UUID):
    program = program_service.get_program(current_principal(), program_id)
    return jsonify(program_service.subject_overview(program, subject_id, requested_period()))


@bp.post("/<uuid:program_id>/curriculum")
@require_permission("curriculum.manage")
def add_curriculum_entry(program_id: uuid.UUID):
    body = CurriculumEntryCreate.model_validate(json_body())
    program = program_service.get_program(current_principal(), program_id)
    program_service.add_to_curriculum(
        program, level=body.level, name=body.name, credits=body.credits, subject_id=body.subject_id, is_required=body.is_required
    )
    db.session.commit()
    return jsonify(program_service.curriculum(program)), 201


@bp.delete("/<uuid:program_id>/curriculum/<uuid:entry_id>")
@require_permission("curriculum.manage")
def remove_curriculum_entry(program_id: uuid.UUID, entry_id: uuid.UUID):
    program = program_service.get_program(current_principal(), program_id)
    program_service.remove_from_curriculum(program, entry_id)
    db.session.commit()
    return jsonify(program_service.curriculum(program))


@bp.get("/<uuid:program_id>/director-candidates")
@require_permission("directors.assign")
def director_candidates(program_id: uuid.UUID):
    program = program_service.get_program(current_principal(), program_id)
    return jsonify(program_service.director_candidates(program))


@bp.put("/<uuid:program_id>/director")
@require_permission("directors.assign")
def assign_director(program_id: uuid.UUID):
    body = DirectorAssignment.model_validate(json_body())
    program = program_service.get_program(current_principal(), program_id)
    director = program_service.assign_director(program, body.professor_id)
    db.session.commit()
    return jsonify({"director": director})


@bp.delete("/<uuid:program_id>")
@require_permission("programs.manage")
def delete_program(program_id: uuid.UUID):
    program = program_service.get_program(current_principal(), program_id)
    program_service.delete_program(program)
    db.session.commit()
    return jsonify({"status": "deleted"})
