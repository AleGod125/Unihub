"""Bulk import: upload a spreadsheet in chunks, map its columns, commit."""
from __future__ import annotations

import io

from tests.conftest import login


def _create_session(client, csrf, entity_type):
    response = client.post(
        "/api/v1/bulk-import/sessions", json={"entityType": entity_type}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["sessionId"]


def _upload(client, csrf, session_id, content: bytes, filename: str, *, chunk_size: int | None = None):
    chunk_size = chunk_size or len(content) or 1
    chunks = [content[i : i + chunk_size] for i in range(0, len(content), chunk_size)] or [b""]
    total = len(chunks)
    for index, chunk in enumerate(chunks):
        response = client.post(
            f"/api/v1/bulk-import/sessions/{session_id}/chunks",
            data={"chunk": (io.BytesIO(chunk), filename), "index": str(index), "total": str(total)},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 200, response.get_json()
    response = client.post(
        f"/api/v1/bulk-import/sessions/{session_id}/finalize", json={"filename": filename}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def _commit(client, csrf, session_id, mapping):
    return client.post(
        f"/api/v1/bulk-import/sessions/{session_id}/commit", json={"mapping": mapping}, headers={"X-CSRF-Token": csrf}
    )


def test_only_the_rector_can_start_an_import(client, world):
    csrf = login(client, "bbeta1@up.edu.co")  # dean, not rector
    response = client.post(
        "/api/v1/bulk-import/sessions", json={"entityType": "profesores"}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 403


def test_session_reports_the_fields_for_its_entity_type(client, world):
    csrf = login(client, "rector@up.edu.co")
    response = client.post(
        "/api/v1/bulk-import/sessions", json={"entityType": "estudiantes"}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 201
    keys = {f["key"] for f in response.get_json()["fields"]}
    assert {"given_names", "first_surname", "document_number", "program", "student_code"} <= keys


def test_bulk_import_of_professors_one_row_fails_without_aborting_the_rest(client, world):
    csrf = login(client, "rector@up.edu.co")
    session_id = _create_session(client, csrf, "profesores")

    csv_content = (
        "Nombres,Apellido,Documento,Facultad,Grado\n"
        "Laura,Gomez,900111222,Ingeniería,maestria\n"
        "Mario,Diaz,900333444,Facultad Inexistente,doctorado\n"
    ).encode("utf-8")
    preview = _upload(client, csrf, session_id, csv_content, "profesores.csv", chunk_size=40)
    assert preview["headers"] == ["Nombres", "Apellido", "Documento", "Facultad", "Grado"]
    assert len(preview["preview"]) == 2

    mapping = {
        "given_names": "Nombres",
        "first_surname": "Apellido",
        "document_number": "Documento",
        "faculty": "Facultad",
        "academic_degree": "Grado",
    }
    response = _commit(client, csrf, session_id, mapping)
    assert response.status_code == 200, response.get_json()
    body = response.get_json()
    assert body["created"] == 1
    assert body["failed"] == 1
    assert body["errors"][0]["row"] == 3
    assert "Facultad Inexistente" in body["errors"][0]["message"]

    directory = client.get("/api/v1/students?q=Gomez").get_json()  # not a professor endpoint, just sanity it's wired
    assert directory["total"] == 0  # Laura is a professor, not a student

    # The session is cleaned up after commit.
    assert client.delete(f"/api/v1/bulk-import/sessions/{session_id}", headers={"X-CSRF-Token": csrf}).status_code == 404


def test_bulk_import_of_students_generates_code_and_email_when_not_mapped(client, world):
    csrf = login(client, "rector@up.edu.co")
    session_id = _create_session(client, csrf, "estudiantes")

    csv_content = ("Nombres,Apellido,Documento,Programa\nSofia,Reyes,800111,SIS\n").encode("utf-8")
    _upload(client, csrf, session_id, csv_content, "estudiantes.csv")

    mapping = {
        "given_names": "Nombres",
        "first_surname": "Apellido",
        "document_number": "Documento",
        "program": "Programa",
    }
    response = _commit(client, csrf, session_id, mapping)
    assert response.status_code == 200, response.get_json()
    assert response.get_json() == {"created": 1, "failed": 0, "errors": []}

    listing = client.get("/api/v1/students?q=Reyes").get_json()
    assert listing["total"] == 1
    student = listing["items"][0]
    assert student["code"].startswith("2026-1SIS")
    assert student["email"] and student["email"].endswith("@up.edu.co")


def test_bulk_import_can_assign_deans_and_directors_to_existing_professors(client, world):
    csrf = login(client, "rector@up.edu.co")

    # Pedro (prof_a) is a professor of Ingeniería; make him dean of Salud instead of Berta.
    document = world.prof_a.profile.document_number

    dean_session = _create_session(client, csrf, "decanos")
    _upload(client, csrf, dean_session, f"Facultad,Documento\nSAL,{document}\n".encode(), "decanos.csv")
    dean_response = _commit(client, csrf, dean_session, {"faculty": "Facultad", "professor_document": "Documento"})
    assert dean_response.status_code == 200, dean_response.get_json()
    assert dean_response.get_json() == {"created": 1, "failed": 0, "errors": []}

    faculties = client.get(f"/api/v1/metrics/faculties/{world.f2.id}?period=2026-1").get_json()
    assert faculties["faculty"]["dean"]["name"] == "Pedro Alfa"

    director_session = _create_session(client, csrf, "directores")
    _upload(client, csrf, director_session, f"Programa,Documento\nSIS,{document}\n".encode(), "directores.csv")
    director_response = _commit(
        client, csrf, director_session, {"program": "Programa", "professor_document": "Documento"}
    )
    assert director_response.status_code == 200, director_response.get_json()
    assert director_response.get_json() == {"created": 1, "failed": 0, "errors": []}

    program = client.get(f"/api/v1/programs/{world.p1.id}?period=2026-1").get_json()
    assert program["director"]["name"] == "Pedro Alfa"


def test_bulk_import_of_faculties_and_then_programs_into_them(client, world):
    csrf = login(client, "rector@up.edu.co")

    faculty_session = _create_session(client, csrf, "facultades")
    _upload(client, csrf, faculty_session, "Nombre\nFacultad de Artes\n".encode(), "facultades.csv")
    faculty_response = _commit(client, csrf, faculty_session, {"faculty_name": "Nombre"})
    assert faculty_response.status_code == 200, faculty_response.get_json()
    assert faculty_response.get_json() == {"created": 1, "failed": 0, "errors": []}

    created = client.get("/api/v1/faculties").get_json()
    artes = next(f for f in created if f["name"] == "Facultad de Artes")
    assert artes["code"] == "ART"  # generated, never typed

    program_session = _create_session(client, csrf, "programas")
    program_preview = _upload(
        client,
        csrf,
        program_session,
        "Programa,Facultad,Semestres,Jornada\nMúsica,ART,8,nocturna\n".encode(),
        "programas.csv",
    )
    # A plain, naturally-named header must be auto-mapped: the rector should
    # not have to map columns by hand when the file already matches our words.
    assert program_preview["suggestedMapping"] == {
        "program_name": "Programa",
        "faculty": "Facultad",
        "level": None,
        "modality": None,
        "shift": "Jornada",
        "duration_semesters": "Semestres",
    }
    program_response = _commit(
        client,
        csrf,
        program_session,
        {"program_name": "Programa", "faculty": "Facultad", "duration_semesters": "Semestres", "shift": "Jornada"},
    )
    assert program_response.status_code == 200, program_response.get_json()
    assert program_response.get_json() == {"created": 1, "failed": 0, "errors": []}

    programs = client.get(f"/api/v1/programs?facultyId={artes['id']}").get_json()
    musica = next(p for p in programs if p["name"] == "Música")
    assert musica["shift"] == "nocturna"
    assert musica["durationSemesters"] == 8


def test_resuming_an_upload_lists_the_chunks_already_received(client, world):
    csrf = login(client, "rector@up.edu.co")
    session_id = _create_session(client, csrf, "facultades")

    client.post(
        f"/api/v1/bulk-import/sessions/{session_id}/chunks",
        data={"chunk": (io.BytesIO(b"Nombre\n"), "f.csv"), "index": "0", "total": "2"},
        headers={"X-CSRF-Token": csrf},
    )
    status = client.get(f"/api/v1/bulk-import/sessions/{session_id}/chunks")
    assert status.status_code == 200
    assert status.get_json() == {"received": [0], "totalChunks": 2}


def test_an_unknown_session_is_reported_clearly(client, world):
    csrf = login(client, "rector@up.edu.co")
    response = client.post(
        "/api/v1/bulk-import/sessions/not-a-real-id/finalize",
        json={"filename": "x.csv"},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 404
