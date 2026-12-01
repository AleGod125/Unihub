"""Admissions: Admisiones registers new students; the rector can read the records."""
from __future__ import annotations

import uuid

from flask import Blueprint, jsonify, request, send_file

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..extensions import db
from ..models import University
from ..services import admission_service, mailer

bp = Blueprint("admissions", __name__)


@bp.get("/options")
@require_permission("admissions.manage")
def options():
    return jsonify(admission_service.options(current_principal()))


@bp.post("")
@require_permission("admissions.manage")
def create():
    principal = current_principal()
    result = admission_service.create(principal, request.form, request.files)
    db.session.commit()
    result["email"] = mailer.send_credentials(
        to=result["contactEmail"], name=result["name"], role="estudiante",
        university=db.session.get(University, principal.user.university_id).name,
        institutional_email=result["institutionalEmail"], activation_code=result["activationCode"],
    )
    return jsonify(result), 201


@bp.get("")
@require_permission("admissions.read")
def listing():
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("perPage", 25, type=int)))
    return jsonify(admission_service.listing(
        current_principal(), query=request.args.get("q"), period=request.args.get("period"), page=page, per_page=per_page))


@bp.get("/<uuid:application_id>")
@require_permission("admissions.read")
def detail(application_id: uuid.UUID):
    return jsonify(admission_service.get(current_principal(), application_id))


@bp.get("/<uuid:application_id>/files/<kind>")
@require_permission("admissions.read")
def photo(application_id: uuid.UUID, kind: str):
    stored, path = admission_service.photo(current_principal(), application_id, kind)
    response = send_file(path, mimetype=stored.content_type, max_age=0)
    response.headers["Cache-Control"] = "private, no-store"
    return response
