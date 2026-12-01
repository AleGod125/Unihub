"""Admisiones registers new students with three photos; everything goes through HTTP."""
from __future__ import annotations

import io
import struct
import zlib

from sqlalchemy import select

from app.extensions import db
from app.models import AdmissionApplication, Profile, RoleAssignment, Student
from tests.conftest import login, make_person

H = "X-CSRF-Token"


def png(side: int = 500) -> bytes:
    """A valid, tiny-on-disk PNG of side×side pixels."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    raw = b"".join(b"\x00" + b"\x80" * side for _ in range(side))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def form(program, document="1002003004", **over):
    data = {
        "givenNames": "Laura Sofía", "firstSurname": "Prueba", "secondSurname": "Admisión", "documentType": "CC",
        "documentNumber": document, "phone": "300 123 4567", "contactEmail": "laura@example.com", "programId": str(program.id),
    }
    data.update(over)
    for key in ("documentFront", "documentBack", "face"):
        data.setdefault(key, (io.BytesIO(png()), f"{key}.png"))
    return data


def as_admisiones(client, world):
    _, user = make_person(world.university, "Ada", "Admisiones", None, "aadmisiones1@up.edu.co")
    db.session.add(RoleAssignment(user_id=user.id, role="admisiones", university_id=world.university.id, starts_on=world.current.starts_on))
    db.session.commit()
    return login(client, user.email)


def post(client, token, data):
    return client.post("/api/v1/admissions", data=data, headers={H: token}, content_type="multipart/form-data")


def test_admisiones_registers_a_student_with_account_photos_and_code(client, world):
    token = as_admisiones(client, world)
    response = post(client, token, form(world.p1))
    assert response.status_code == 201, response.get_json()
    body = response.get_json()
    assert body["institutionalEmail"].endswith("@up.edu.co") and len(body["activationCode"]) >= 6
    assert body["studentCode"].startswith("2026-1SIS")
    application = db.session.scalar(select(AdmissionApplication))
    student = db.session.get(Student, application.student_id)
    assert student.program_id == world.p1.id and student.current_level == 1
    assert db.session.scalar(select(RoleAssignment).where(RoleAssignment.user_id == application.user_id, RoleAssignment.role == "estudiante"))
    for kind in ("front", "back", "face"):
        photo = client.get(f"/api/v1/admissions/{application.id}/files/{kind}")
        assert photo.status_code == 200 and photo.data[:4] == b"\x89PNG"
        assert photo.headers["Cache-Control"] == "private, no-store"
    assert client.get("/api/v1/admissions").get_json()["total"] == 1


def test_only_admisiones_creates_and_only_admisiones_or_rector_read(client, world):
    token = as_admisiones(client, world)
    created = post(client, token, form(world.p1)).get_json()
    client.post("/api/v1/auth/logout", headers={H: token})
    for email in ("palfa1@up.edu.co", "anae1@up.edu.co"):
        t = login(client, email)
        assert post(client, t, form(world.p1, document="55555555")).status_code == 403
        assert client.get("/api/v1/admissions").status_code == 403
        assert client.get(f"/api/v1/admissions/{created['id']}/files/face").status_code == 403
        client.post("/api/v1/auth/logout", headers={H: t})
    t = login(client, world.rector.email)
    assert client.get("/api/v1/admissions").status_code == 200
    assert client.get(f"/api/v1/admissions/{created['id']}/files/face").status_code == 200
    assert post(client, t, form(world.p1, document="55555555")).status_code == 403


def test_duplicate_document_is_rejected_and_nothing_is_left_behind(client, world):
    token = as_admisiones(client, world)
    assert post(client, token, form(world.p1)).status_code == 201
    again = post(client, token, form(world.p1))
    assert again.status_code == 409 and "documento" in again.get_json()["error"]["message"]
    assert len(db.session.scalars(select(AdmissionApplication)).all()) == 1
    assert len(db.session.scalars(select(Profile).where(Profile.document_number == "1002003004")).all()) == 1


def test_bad_or_small_photos_and_bad_fields_are_rejected(client, world):
    token = as_admisiones(client, world)
    bad = post(client, token, form(world.p1, document="777777", face=(io.BytesIO(b"not an image at all"), "x.jpg")))
    assert bad.status_code == 422 and bad.get_json()["error"]["code"] == "invalid_image"
    small = post(client, token, form(world.p1, document="777777", face=(io.BytesIO(png(200)), "x.png")))
    assert small.get_json()["error"]["code"] == "image_too_small"
    missing = form(world.p1, document="777777")
    del missing["documentBack"]
    assert post(client, token, missing).get_json()["error"]["code"] == "missing_photo"
    assert post(client, token, form(world.p1, document="777777", phone="abc")).get_json()["error"]["code"] == "invalid_phone"
    assert post(client, token, form(world.p1, document="777777", contactEmail="nope")).get_json()["error"]["code"] == "invalid_email"
    assert post(client, token, form(world.p1, document="777777", documentType="XX")).get_json()["error"]["code"] == "invalid_document_type"
    assert db.session.scalar(select(AdmissionApplication)) is None


def test_photos_can_be_skipped_only_when_the_demo_switch_is_on(client, world, app):
    token = as_admisiones(client, world)
    data = form(world.p1, "1002003777", skipPhotos="true")
    for key in ("documentFront", "documentBack", "face"):
        data.pop(key)
    app.config["ADMISSIONS_ALLOW_SKIP_PHOTOS"] = False
    assert post(client, token, dict(data)).status_code == 422
    app.config["ADMISSIONS_ALLOW_SKIP_PHOTOS"] = True
    response = post(client, token, dict(data))
    assert response.status_code == 201
    assert response.get_json()["photos"] == {"front": False, "back": False, "face": False}
    assert client.get(f"/api/v1/admissions/{response.get_json()['id']}/files/face").status_code == 404
