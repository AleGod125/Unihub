"""Hiring a professor and ending someone's employment (rector only)."""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..extensions import db
from ..models import University
from ..schemas.requests import ProfessorHire
from ..services import faculty_service, mailer, people_service, program_service
from ._helpers import json_body

bp = Blueprint("people", __name__)


@bp.post("/professors")
@require_permission("people.manage")
def hire_professor():
    body = ProfessorHire.model_validate(json_body())
    principal = current_principal()
    program = None
    if body.role == "director":
        if not body.program_id:
            raise ApiError("missing_program", "Selecciona el programa que va a dirigir.", 422)
        program = program_service.get_program(principal, body.program_id)
        faculty = program.faculty
    else:
        if not body.faculty_id:
            raise ApiError("missing_faculty", "Selecciona la facultad.", 422)
        faculty = faculty_service.get_faculty(principal, body.faculty_id)
    university = db.session.get(University, principal.user.university_id)
    result = people_service.hire_professor(
        university, given_names=body.given_names, first_surname=body.first_surname,
        second_surname=body.second_surname, document_type=body.document_type, document_number=body.document_number,
        faculty=faculty, employment=body.employment, academic_degree=body.academic_degree,
        role=body.role, program=program,
    )
    db.session.commit()
    result["email"] = mailer.send_credentials(
        to=body.contact_email, name=result["professor"]["name"], role=body.role, university=university.name,
        institutional_email=result["professor"]["email"], activation_code=result["activationCode"],
    )
    return jsonify(result), 201


@bp.post("/<uuid:user_id>/deactivate")
@require_permission("people.manage")
def deactivate_person(user_id: uuid.UUID):
    result = people_service.deactivate_person(current_principal(), user_id)
    db.session.commit()
    return jsonify(result)
