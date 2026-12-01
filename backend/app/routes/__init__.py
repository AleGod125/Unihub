"""REST API v1. One blueprint per domain, all mounted under /api/v1."""
from __future__ import annotations

from flask import Blueprint, Flask

from . import academic, admissions, auth, bulk_import, communication, faculties, finance, grades, health, institution, metrics, people, performance, programs, rooms, students


def register_routes(app: Flask) -> None:
    api = Blueprint("api_v1", __name__)
    api.register_blueprint(health.bp)
    api.register_blueprint(auth.bp, url_prefix="/auth")
    api.register_blueprint(institution.bp)
    api.register_blueprint(metrics.bp, url_prefix="/metrics")
    api.register_blueprint(faculties.bp, url_prefix="/faculties")
    api.register_blueprint(programs.bp, url_prefix="/programs")
    api.register_blueprint(performance.bp, url_prefix="/performance")
    api.register_blueprint(finance.bp, url_prefix="/finance")
    api.register_blueprint(students.bp, url_prefix="/students")
    api.register_blueprint(people.bp, url_prefix="/people")
    api.register_blueprint(bulk_import.bp, url_prefix="/bulk-import")
    api.register_blueprint(admissions.bp, url_prefix="/admissions")
    api.register_blueprint(academic.bp)
    api.register_blueprint(communication.bp)
    api.register_blueprint(rooms.bp)
    api.register_blueprint(grades.bp)
    app.register_blueprint(api, url_prefix=f"{app.config['API_PREFIX']}/v1")
    rooms.register_room_socket(app)
