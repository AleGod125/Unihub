"""Consistent JSON error responses: {"error": {"code": ..., "message": ...}}."""
from __future__ import annotations

from flask import Flask, jsonify
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

from ..extensions import db


class ApiError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, details: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details


class NotFound(ApiError):
    def __init__(self, message: str = "No encontramos el recurso solicitado.") -> None:
        super().__init__("not_found", message, 404)


class Forbidden(ApiError):
    def __init__(self, message: str = "Tu rol no tiene acceso a esta información.") -> None:
        super().__init__("forbidden", message, 403)


class Unauthorized(ApiError):
    def __init__(self, message: str = "Inicia sesión para continuar.") -> None:
        super().__init__("unauthorized", message, 401)


def error_response(code: str, message: str, status: int, details: dict | None = None):
    body: dict = {"code": code, "message": message}
    if details:
        body["details"] = details
    return jsonify({"error": body}), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        return error_response(err.code, err.message, err.status, err.details)

    @app.errorhandler(ValidationError)
    def handle_validation_error(err: ValidationError):
        fields = {".".join(str(p) for p in e["loc"]): e["msg"] for e in err.errors()}
        return error_response("invalid_request", "Revisa los datos enviados.", 422, {"fields": fields})

    @app.errorhandler(HTTPException)
    def handle_http_error(err: HTTPException):
        return error_response(err.name.lower().replace(" ", "_"), err.description or err.name, err.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        # Log the full trace server-side; never leak internals to the client.
        app.logger.exception("Error no controlado: %s", err)
        db.session.rollback()
        return error_response("server_error", "Ocurrió un error inesperado en UniHub. Inténtalo de nuevo.", 500)
