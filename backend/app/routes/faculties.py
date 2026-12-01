from __future__ import annotations

import uuid

from flask import Blueprint, jsonify

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..extensions import db
from ..schemas.requests import DeanAssignment, FacultyCreate, FacultyUpdate, ProgramCreate
from ..services import faculty_service, program_service
from ..services.periods import previous_period
from ._helpers import json_body, requested_period

bp = Blueprint("faculties", __name__)


@bp.get("")
@require_permission("faculties.read")
def list_faculties():
    return jsonify(faculty_service.list_faculties(current_principal(), requested_period()))


@bp.post("")
@require_permission("faculties.manage")
def create_faculty():
    body = FacultyCreate.model_validate(json_body())
    faculty = faculty_service.create_faculty(current_principal().user.university_id, body.name)
    db.session.commit()
    period = requested_period()
    return jsonify(faculty_service.faculty_summary(faculty, period, previous_period(period))), 201


@bp.patch("/<uuid:faculty_id>")
@require_permission("faculties.manage")
def update_faculty(faculty_id: uuid.UUID):
    body = FacultyUpdate.model_validate(json_body())
    faculty = faculty_service.get_faculty(current_principal(), faculty_id)
    faculty_service.update_faculty(faculty, name=body.name, code=body.code, is_active=body.is_active)
    db.session.commit()
    period = requested_period()
    return jsonify(faculty_service.faculty_summary(faculty, period, previous_period(period)))


@bp.get("/<uuid:faculty_id>/dean-candidates")
@require_permission("deans.assign")
def dean_candidates(faculty_id: uuid.UUID):
    faculty = faculty_service.get_faculty(current_principal(), faculty_id)
    return jsonify(faculty_service.dean_candidates(faculty))


@bp.put("/<uuid:faculty_id>/dean")
@require_permission("deans.assign")
def assign_dean(faculty_id: uuid.UUID):
    body = DeanAssignment.model_validate(json_body())
    faculty = faculty_service.get_faculty(current_principal(), faculty_id)
    dean = faculty_service.assign_dean(faculty, body.professor_id)
    db.session.commit()
    return jsonify({"dean": dean})


@bp.delete("/<uuid:faculty_id>")
@require_permission("faculties.manage")
def delete_faculty(faculty_id: uuid.UUID):
    faculty = faculty_service.get_faculty(current_principal(), faculty_id)
    faculty_service.delete_faculty(faculty)
    db.session.commit()
    return jsonify({"status": "deleted"})


@bp.post("/<uuid:faculty_id>/programs")
@require_permission("programs.manage")
def create_program(faculty_id: uuid.UUID):
    """Programs are created from their faculty, which is always known from the URL."""
    body = ProgramCreate.model_validate(json_body())
    faculty = faculty_service.get_faculty(current_principal(), faculty_id)
    program = program_service.create_program(
        faculty, name=body.name, level=body.level, modality=body.modality, shift=body.shift, duration_semesters=body.duration_semesters
    )
    db.session.commit()
    period = requested_period()
    return jsonify(program_service.program_summary(program, period, previous_period(period))), 201
