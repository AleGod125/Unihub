from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..auth.decorators import require_permission
from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..services import bulk_import_service as bulk_import
from ._helpers import json_body

bp = Blueprint("bulk_import", __name__)


@bp.post("/sessions")
@require_permission("people.import")
def create_session():
    body = json_body()
    entity_type = body.get("entityType")
    if not entity_type:
        raise ApiError("missing_field", "Indica qué tipo de datos vas a importar.", 422)
    return jsonify(bulk_import.create_session(entity_type)), 201


@bp.post("/sessions/<session_id>/chunks")
@require_permission("people.import")
def upload_chunk(session_id: str):
    file = request.files.get("chunk")
    if not file:
        raise ApiError("missing_field", "No llegó ninguna parte del archivo.", 422)
    try:
        index = int(request.form["index"])
        total = int(request.form["total"])
    except (KeyError, ValueError) as err:
        raise ApiError("invalid_request", "Falta el índice o el total de partes.", 422) from err
    bulk_import.receive_chunk(session_id, index, total, file.read())
    return jsonify({"received": index})


@bp.get("/sessions/<session_id>/chunks")
@require_permission("people.import")
def list_received_chunks(session_id: str):
    return jsonify(bulk_import.received_chunks(session_id))


@bp.post("/sessions/<session_id>/finalize")
@require_permission("people.import")
def finalize_session(session_id: str):
    body = json_body()
    filename = body.get("filename")
    if not filename:
        raise ApiError("missing_field", "Falta el nombre del archivo.", 422)
    return jsonify(bulk_import.finalize(session_id, filename))


@bp.post("/sessions/<session_id>/commit")
@require_permission("people.import")
def commit_session(session_id: str):
    body = json_body()
    mapping = body.get("mapping")
    if not isinstance(mapping, dict):
        raise ApiError("missing_field", "Falta el mapeo de columnas.", 422)
    university_id = current_principal().user.university_id
    return jsonify(bulk_import.commit(university_id, session_id, mapping))


@bp.delete("/sessions/<session_id>")
@require_permission("people.import")
def discard_session(session_id: str):
    bulk_import.discard(session_id)
    return jsonify({"status": "deleted"})
