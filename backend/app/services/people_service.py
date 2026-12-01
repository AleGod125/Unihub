"""Hiring and firing: giving a professor an institutional account, and ending
someone's employment (blocks their login, ends every role they currently hold).
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select

from ..auth.principal import Principal
from ..core.errors import ApiError, NotFound
from ..extensions import db
from ..models import Faculty, Professor, Profile, Program, RoleAssignment, University, User
from . import faculty_service, program_service
from .auth_service import issue_activation_code
from .bulk_import_service import ACADEMIC_DEGREES, DOCUMENT_TYPES, EMPLOYMENT_TYPES
from .institutional_email import create_user_with_institutional_email
from .serializers import person


def hire_professor(university: University, *, given_names: str, first_surname: str, second_surname: str | None,
                   document_type: str, document_number: str, faculty: Faculty, employment: str,
                   academic_degree: str, role: str = "profesor", program: Program | None = None) -> dict:
    """Creates the person, their institutional account and a profesor role, starting today.

    Every decano and director is a professor first, so hiring "as decano/director" also appoints them
    (ending the current holder's term, as in the regular appointment flows).
    """
    if role not in {"profesor", "decano", "director"}:
        raise ApiError("invalid_role", f"Cargo inválido: «{role}».", 422)
    if role == "director" and program is None:
        raise ApiError("missing_program", "Selecciona el programa que va a dirigir.", 422)
    if document_type not in DOCUMENT_TYPES:
        raise ApiError("invalid_document_type", f"Tipo de documento inválido: «{document_type}».", 422)
    if employment not in EMPLOYMENT_TYPES:
        raise ApiError("invalid_employment", f"Tipo de vinculación inválido: «{employment}».", 422)
    if academic_degree not in ACADEMIC_DEGREES:
        raise ApiError("invalid_degree", f"Grado académico inválido: «{academic_degree}».", 422)

    profile = Profile(
        university_id=university.id, given_names=given_names, first_surname=first_surname,
        second_surname=second_surname, document_type=document_type, document_number=document_number,
    )
    db.session.add(profile)
    db.session.flush()
    user = create_user_with_institutional_email(university, profile.id, given_names, first_surname, second_surname)
    today = date.today()
    professor = Professor(university_id=university.id, profile_id=profile.id, faculty_id=faculty.id,
                          employment=employment, academic_degree=academic_degree, hired_on=today)
    db.session.add(professor)
    db.session.add(RoleAssignment(user_id=user.id, role="profesor", university_id=university.id, starts_on=today))
    db.session.flush()
    code = issue_activation_code(user)
    appointment = None
    if role == "decano":
        faculty_service.assign_dean(faculty, professor.id)
        appointment = {"role": "decano", "unit": faculty.name}
    elif role == "director":
        program_service.assign_director(program, professor.id)
        appointment = {"role": "director", "unit": program.name}
    return {"professor": person(profile, user), "activationCode": code, "appointment": appointment}


def deactivate_person(principal: Principal, user_id: uuid.UUID) -> dict:
    """Fires someone: blocks their login and ends every role (decano, director, profesor) they hold today."""
    target = db.session.get(User, user_id)
    if not target or target.university_id != principal.user.university_id:
        raise NotFound("No encontramos esa persona.")
    if target.id == principal.user.id:
        raise ApiError("cannot_fire_self", "No puedes despedirte a ti mismo.", 409)
    if target.status == "disabled":
        raise ApiError("already_disabled", "Esa cuenta ya está deshabilitada.", 409)
    current_roles = list(
        db.session.scalars(select(RoleAssignment).where(RoleAssignment.user_id == target.id, RoleAssignment.ends_on.is_(None)))
    )
    if any(r.role == "rector" for r in current_roles):
        raise ApiError("cannot_fire_rector", "El rector no se puede despedir desde aquí.", 403)

    professor = db.session.scalar(select(Professor).where(Professor.profile_id == target.profile_id))
    if professor:
        professor.is_active = False
    today = date.today()
    for role in current_roles:
        role.ends_on = today
    target.status = "disabled"
    db.session.flush()
    return {"userId": str(target.id), "status": target.status}
