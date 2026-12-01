"""Deleting faculties/programs and editing tuition: real constraints, not just UI buttons."""
from tests.conftest import login


def test_rector_can_create_and_delete_an_empty_faculty(client, world):
    csrf = login(client, "rector@up.edu.co")

    created = client.post("/api/v1/faculties", json={"name": "Facultad de Artes"}, headers={"X-CSRF-Token": csrf})
    assert created.status_code == 201, created.get_json()
    body = created.get_json()
    # Nobody types the code: it is generated from the name.
    assert body["code"] == "ART"
    faculty_id = body["id"]

    deleted = client.delete(f"/api/v1/faculties/{faculty_id}", headers={"X-CSRF-Token": csrf})
    assert deleted.status_code == 200, deleted.get_json()

    remaining = {f["id"] for f in client.get("/api/v1/faculties").get_json()}
    assert faculty_id not in remaining


def test_faculty_codes_are_disambiguated_automatically(client, world):
    csrf = login(client, "rector@up.edu.co")
    first = client.post("/api/v1/faculties", json={"name": "Facultad de Artes"}, headers={"X-CSRF-Token": csrf})
    second = client.post("/api/v1/faculties", json={"name": "Facultad de Artesanías"}, headers={"X-CSRF-Token": csrf})
    assert first.get_json()["code"] == "ART"
    assert second.get_json()["code"] == "ART2"


def test_cannot_delete_a_faculty_with_programs_or_professors(client, world):
    csrf = login(client, "rector@up.edu.co")
    response = client.delete(f"/api/v1/faculties/{world.f1.id}", headers={"X-CSRF-Token": csrf})
    assert response.status_code == 409
    message = response.get_json()["error"]["message"]
    assert "programa" in message and "profesor" in message

    # The faculty is untouched.
    assert client.get(f"/api/v1/faculties/{world.f1.id}/dean-candidates").status_code == 200


def test_rector_can_create_and_delete_an_empty_program(client, world):
    csrf = login(client, "rector@up.edu.co")

    # Created from the faculty's own route: the faculty is never passed in the body.
    created = client.post(
        f"/api/v1/faculties/{world.f2.id}/programs",
        json={"name": "Odontología", "durationSemesters": 10},
        headers={"X-CSRF-Token": csrf},
    )
    assert created.status_code == 201, created.get_json()
    body = created.get_json()
    assert body["level"] == "pregrado" and body["modality"] == "presencial" and body["shift"] == "diurna"
    assert body["code"] == "ODO"  # generated, never typed
    program_id = body["id"]

    deleted = client.delete(f"/api/v1/programs/{program_id}", headers={"X-CSRF-Token": csrf})
    assert deleted.status_code == 200, deleted.get_json()
    assert client.get(f"/api/v1/programs/{program_id}").status_code == 404


def test_creating_a_program_rejects_an_invalid_level_or_shift(client, world):
    csrf = login(client, "rector@up.edu.co")
    bad_level = client.post(
        f"/api/v1/faculties/{world.f2.id}/programs",
        json={"name": "Programa X", "durationSemesters": 8, "level": "inventado"},
        headers={"X-CSRF-Token": csrf},
    )
    assert bad_level.status_code == 422
    bad_shift = client.post(
        f"/api/v1/faculties/{world.f2.id}/programs",
        json={"name": "Programa Y", "durationSemesters": 8, "shift": "vespertina"},
        headers={"X-CSRF-Token": csrf},
    )
    assert bad_shift.status_code == 422


def test_the_same_program_name_can_exist_in_two_jornadas(client, world):
    """Arquitectura diurna and Arquitectura nocturna are different programs under one faculty."""
    csrf = login(client, "rector@up.edu.co")
    day = client.post(
        f"/api/v1/faculties/{world.f2.id}/programs",
        json={"name": "Arquitectura", "durationSemesters": 10, "shift": "diurna"},
        headers={"X-CSRF-Token": csrf},
    )
    night = client.post(
        f"/api/v1/faculties/{world.f2.id}/programs",
        json={"name": "Arquitectura", "durationSemesters": 10, "shift": "nocturna"},
        headers={"X-CSRF-Token": csrf},
    )
    assert day.status_code == 201 and night.status_code == 201
    assert day.get_json()["shift"] == "diurna" and night.get_json()["shift"] == "nocturna"
    # Same base name, so the generator disambiguates the second code on its own.
    assert day.get_json()["code"] != night.get_json()["code"]

    # The exact same name and jornada twice, though, is a real duplicate.
    duplicate = client.post(
        f"/api/v1/faculties/{world.f2.id}/programs",
        json={"name": "Arquitectura", "durationSemesters": 10, "shift": "diurna"},
        headers={"X-CSRF-Token": csrf},
    )
    assert duplicate.status_code == 409


def test_an_empty_program_can_be_deleted_but_one_with_students_or_groups_cannot(client, world):
    csrf = login(client, "rector@up.edu.co")

    # p2 (Industrial) has neither students nor course sections in this fixture.
    empty = client.delete(f"/api/v1/programs/{world.p2.id}", headers={"X-CSRF-Token": csrf})
    assert empty.status_code == 200, empty.get_json()

    # p1 (Sistemas) has students and a course section; p3 (Enfermería) too.
    blocked_students = client.delete(f"/api/v1/programs/{world.p1.id}", headers={"X-CSRF-Token": csrf})
    assert blocked_students.status_code == 409
    assert "estudiante" in blocked_students.get_json()["error"]["message"]

    blocked_other_faculty = client.delete(f"/api/v1/programs/{world.p3.id}", headers={"X-CSRF-Token": csrf})
    assert blocked_other_faculty.status_code == 409


def test_non_rector_roles_cannot_manage_faculties_or_programs(client, world):
    csrf = login(client, "bbeta1@up.edu.co")  # dean of Salud
    assert client.post("/api/v1/faculties", json={"name": "X"}, headers={"X-CSRF-Token": csrf}).status_code == 403
    assert client.delete(f"/api/v1/faculties/{world.f2.id}", headers={"X-CSRF-Token": csrf}).status_code == 403
    assert (
        client.post(
            f"/api/v1/faculties/{world.f2.id}/programs",
            json={"name": "X", "durationSemesters": 8},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/programs/{world.p3.id}", headers={"X-CSRF-Token": csrf}).status_code == 403


def test_rector_can_set_and_update_tuition_for_a_program_and_period(client, world):
    from sqlalchemy import select

    from app.extensions import db
    from app.models import TuitionFee

    csrf = login(client, "rector@up.edu.co")

    missing = client.get(f"/api/v1/finance/programs/{world.p1.id}/tuition?period={world.current.code}")
    assert missing.status_code == 200
    assert missing.get_json()["amount"] is None

    set_response = client.put(
        f"/api/v1/finance/programs/{world.p1.id}/tuition?period={world.current.code}",
        json={"amount": 7_000_000},
        headers={"X-CSRF-Token": csrf},
    )
    assert set_response.status_code == 200
    assert set_response.get_json()["amount"] == 7_000_000

    now = client.get(f"/api/v1/finance/programs/{world.p1.id}/tuition?period={world.current.code}")
    assert now.get_json()["amount"] == 7_000_000

    # Setting it again updates the same row rather than creating a second one.
    update_response = client.put(
        f"/api/v1/finance/programs/{world.p1.id}/tuition?period={world.current.code}",
        json={"amount": 7_500_000},
        headers={"X-CSRF-Token": csrf},
    )
    assert update_response.status_code == 200
    assert update_response.get_json()["amount"] == 7_500_000
    rows = db.session.scalars(select(TuitionFee).where(TuitionFee.program_id == world.p1.id)).all()
    assert len(rows) == 1
    assert int(rows[0].amount) == 7_500_000


def test_tuition_rejects_negative_amounts_and_unknown_programs(client, world):
    import uuid

    csrf = login(client, "rector@up.edu.co")
    negative = client.put(
        f"/api/v1/finance/programs/{world.p1.id}/tuition?period={world.current.code}",
        json={"amount": -1},
        headers={"X-CSRF-Token": csrf},
    )
    assert negative.status_code == 422

    unknown = client.put(
        f"/api/v1/finance/programs/{uuid.uuid4()}/tuition?period={world.current.code}",
        json={"amount": 1_000_000},
        headers={"X-CSRF-Token": csrf},
    )
    assert unknown.status_code == 404


def test_only_the_rector_can_read_or_edit_tuition(client, world):
    csrf = login(client, "palfa1@up.edu.co")  # professor, no finance access
    assert client.get(f"/api/v1/finance/programs/{world.p1.id}/tuition?period={world.current.code}").status_code == 403
    assert (
        client.put(
            f"/api/v1/finance/programs/{world.p1.id}/tuition?period={world.current.code}",
            json={"amount": 1},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 403
    )
