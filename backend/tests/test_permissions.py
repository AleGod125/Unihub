"""The API enforces role and scope; hiding buttons in Angular is not the security boundary."""
from tests.conftest import login


def test_signed_out_requests_are_rejected(client, world):
    for url in ("/api/v1/metrics/overview", "/api/v1/finance/overview", "/api/v1/students", "/api/v1/faculties"):
        assert client.get(url).status_code == 401


def test_professor_cannot_reach_university_data(client, world):
    login(client, "palfa1@up.edu.co")
    assert client.get("/api/v1/metrics/overview").status_code == 403
    assert client.get("/api/v1/finance/overview").status_code == 403
    assert client.get("/api/v1/faculties").status_code == 403
    assert client.get(f"/api/v1/metrics/faculties/{world.f1.id}").status_code == 403


def test_professor_only_sees_students_of_their_groups(client, world):
    login(client, "palfa1@up.edu.co")
    body = client.get("/api/v1/students").get_json()
    assert {item["code"] for item in body["items"]} == {"Cs1", "Cs2"}
    # Filtering by another faculty does not widen the scope.
    body = client.get(f"/api/v1/students?facultyId={world.f2.id}").get_json()
    assert body["total"] == 0


def test_dean_is_limited_to_their_faculty(client, world):
    login(client, "bbeta1@up.edu.co")
    assert client.get(f"/api/v1/metrics/faculties/{world.f2.id}").status_code == 200
    assert client.get(f"/api/v1/metrics/faculties/{world.f1.id}").status_code == 403
    assert client.get(f"/api/v1/metrics/programs/{world.p1.id}").status_code == 403
    assert client.get("/api/v1/metrics/overview").status_code == 403
    faculties = client.get("/api/v1/faculties").get_json()
    assert [f["code"] for f in faculties] == ["SAL"]
    students = client.get("/api/v1/students").get_json()
    assert {item["code"] for item in students["items"]} == {"Cs3"}


def _bill_students(world):
    from datetime import date

    from app.extensions import db
    from app.models import Payment, StudentCharge

    paid = StudentCharge(student_id=world.students["s1"].id, period_id=world.current.id, concept="matricula",
                         gross_amount=1000, discount_amount=0, net_amount=1000, due_on=date(2026, 2, 15), status="pagado")
    pending = StudentCharge(student_id=world.students["s3"].id, period_id=world.current.id, concept="matricula",
                            gross_amount=1000, discount_amount=0, net_amount=1000, due_on=date(2026, 2, 15), status="pendiente")
    db.session.add_all([paid, pending])
    db.session.flush()
    db.session.add(Payment(charge_id=paid.id, amount=1000, paid_on=date(2026, 2, 10), method="transferencia"))
    db.session.commit()


def _make_director(world, program):
    from datetime import date

    from app.extensions import db
    from app.models import RoleAssignment

    db.session.add(RoleAssignment(user_id=world.prof_a_user.id, role="director", university_id=world.university.id,
                                  program_id=program.id, starts_on=date(2024, 1, 1)))
    db.session.commit()


def test_dean_sees_the_billing_of_their_faculty_only(client, world):
    _bill_students(world)
    csrf = login(client, "bbeta1@up.edu.co")  # decano de Salud (Enfermería)
    overview = client.get("/api/v1/finance/overview").get_json()
    assert overview["billed"]["value"] == 1000 and overview["studentsBilled"] == 1
    assert [f["name"] for f in overview["byFaculty"]] == ["Salud"]
    assert [p["name"] for p in overview["byProgram"]] == ["Enfermería"]
    charges = client.get("/api/v1/finance/charges").get_json()
    assert charges["total"] == 1 and charges["items"][0]["studentCode"] == world.students["s3"].student_code
    # Another faculty's program narrows to nothing; tuition stays with the rector.
    assert client.get(f"/api/v1/finance/charges?programId={world.p1.id}").get_json()["total"] == 0
    assert client.get(f"/api/v1/finance/programs/{world.p3.id}/tuition").status_code == 403
    assert client.put(f"/api/v1/finance/programs/{world.p3.id}/tuition", json={"amount": 1}, headers={"X-CSRF-Token": csrf}).status_code == 403


def test_director_sees_the_billing_of_their_program_only(client, world):
    _bill_students(world)
    _make_director(world, world.p1)
    login(client, "palfa1@up.edu.co")  # director de Sistemas
    overview = client.get("/api/v1/finance/overview").get_json()
    assert overview["billed"]["value"] == 1000 and overview["collected"]["value"] == 1000
    assert [p["name"] for p in overview["byProgram"]] == ["Sistemas"]
    charges = client.get("/api/v1/finance/charges").get_json()
    assert charges["total"] == 1 and charges["items"][0]["status"] == "pagado"


def test_teaching_a_student_does_not_reveal_their_invoice(client, world):
    # Pedro teaches Ana (Sistemas) but directs Industrial: Ana's invoice is not his to see.
    _bill_students(world)
    _make_director(world, world.p2)
    login(client, "palfa1@up.edu.co")
    assert client.get("/api/v1/finance/overview").get_json()["billed"]["value"] == 0
    assert client.get("/api/v1/finance/charges").get_json()["total"] == 0


def test_student_has_no_institutional_access(client, world):
    login(client, "anae1@up.edu.co")
    for url in ("/api/v1/metrics/overview", "/api/v1/finance/overview", "/api/v1/faculties", "/api/v1/students"):
        assert client.get(url).status_code == 403


def test_rector_sees_everything_and_can_manage(client, world):
    csrf = login(client, "rector@up.edu.co")
    assert client.get("/api/v1/finance/overview").status_code == 200
    assert client.get("/api/v1/students").get_json()["total"] == 4
    created = client.post("/api/v1/faculties", json={"name": "Facultad de Derecho"}, headers={"X-CSRF-Token": csrf})
    assert created.status_code == 201
    duplicate = client.post("/api/v1/faculties", json={"name": "Facultad de Derecho"}, headers={"X-CSRF-Token": csrf})
    assert duplicate.status_code == 409
    dean = client.put(f"/api/v1/faculties/{world.f1.id}/dean", json={"professorId": str(world.prof_a.id)}, headers={"X-CSRF-Token": csrf})
    assert dean.status_code == 200
    assert dean.get_json()["dean"]["email"] == "palfa1@up.edu.co"
    # The new dean now reaches Ingeniería's metrics.
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    login(client, "palfa1@up.edu.co")
    assert client.get(f"/api/v1/metrics/faculties/{world.f1.id}").status_code == 200


def test_rector_assigns_a_director_and_the_new_director_reaches_the_program(client, world):
    csrf = login(client, "rector@up.edu.co")
    candidates = client.get(f"/api/v1/programs/{world.p1.id}/director-candidates").get_json()
    assert any(c["email"] == "palfa1@up.edu.co" for c in candidates)
    director = client.put(
        f"/api/v1/programs/{world.p1.id}/director", json={"professorId": str(world.prof_a.id)}, headers={"X-CSRF-Token": csrf}
    )
    assert director.status_code == 200
    assert director.get_json()["director"]["email"] == "palfa1@up.edu.co"

    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    csrf_director = login(client, "palfa1@up.edu.co")
    assert client.get(f"/api/v1/metrics/programs/{world.p1.id}").status_code == 200

    # A decano cannot appoint directors.
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_director})
    csrf2 = login(client, "bbeta1@up.edu.co")
    assert client.put(
        f"/api/v1/programs/{world.p1.id}/director", json={"professorId": str(world.prof_a.id)}, headers={"X-CSRF-Token": csrf2}
    ).status_code == 403


def test_rector_hires_a_professor_who_can_then_activate_and_sign_in(client, world):
    from sqlalchemy import select

    from app.extensions import db
    from app.models import User

    csrf = login(client, "rector@up.edu.co")
    hired = client.post(
        "/api/v1/people/professors",
        json={
            "givenNames": "Camila", "firstSurname": "Restrepo", "secondSurname": "Diaz",
            "documentNumber": "100200300", "facultyId": str(world.f1.id),
            "employment": "catedra", "academicDegree": "maestria",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert hired.status_code == 201
    body = hired.get_json()
    email = body["professor"]["email"]
    code = body["activationCode"]
    assert email and code

    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    step = client.post("/api/v1/auth/identify", json={"email": email}).get_json()
    assert step == {"next": "activate", "activationCodeRequired": True}
    activated = client.post(
        "/api/v1/auth/activate", json={"email": email, "activationCode": code, "password": "Clave-segura-2026"}
    )
    assert activated.status_code == 200
    assert activated.get_json()["primaryRole"] == "profesor"

    # Only the rector can hire.
    user = db.session.scalar(select(User).where(User.email == email))
    assert user.status == "active"
    new_prof_csrf = client.get_cookie("unihub_csrf", path="/").value
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": new_prof_csrf})
    csrf2 = login(client, "bbeta1@up.edu.co")
    assert client.post(
        "/api/v1/people/professors",
        json={"givenNames": "Otro", "firstSurname": "Mas", "documentNumber": "999", "facultyId": str(world.f1.id),
             "employment": "planta", "academicDegree": "pregrado"},
        headers={"X-CSRF-Token": csrf2},
    ).status_code == 403


def _hire(client, world, csrf, **extra):
    body = {"givenNames": "Nuevo", "firstSurname": "Cargo", "documentNumber": str(10**9 + len(extra)), "employment": "planta",
            "academicDegree": "doctorado", **extra}
    return client.post("/api/v1/people/professors", json=body, headers={"X-CSRF-Token": csrf})


def test_rector_hires_straight_into_a_dean_or_director_post(client, world):
    csrf = login(client, "rector@up.edu.co")
    dean = _hire(client, world, csrf, role="decano", facultyId=str(world.f1.id), documentNumber="2000000001")
    assert dean.status_code == 201
    assert dean.get_json()["appointment"] == {"role": "decano", "unit": "Ingeniería"}
    director = _hire(client, world, csrf, role="director", programId=str(world.p2.id), documentNumber="2000000002")
    assert director.status_code == 201
    assert director.get_json()["appointment"] == {"role": "director", "unit": "Industrial"}

    faculties = {f["code"]: f for f in client.get("/api/v1/faculties").get_json()}
    assert faculties["ING"]["dean"]["email"] == dean.get_json()["professor"]["email"]
    program = client.get(f"/api/v1/programs/{world.p2.id}").get_json()
    assert program["director"]["email"] == director.get_json()["professor"]["email"]

    # A director needs a program; and nobody can be hired straight into any other role.
    assert _hire(client, world, csrf, role="director", documentNumber="2000000003").status_code == 422
    assert _hire(client, world, csrf, role="rector", facultyId=str(world.f1.id), documentNumber="2000000004").status_code == 422


def test_rector_sees_new_hires_without_groups_but_the_dean_does_not(client, world):
    csrf = login(client, "rector@up.edu.co")
    hired = _hire(client, world, csrf, facultyId=str(world.f1.id), documentNumber="2000000005").get_json()["professor"]["email"]
    rows = {r["email"]: r for r in client.get("/api/v1/performance/professors").get_json()}
    assert rows[hired]["sections"] == 0 and rows[hired]["students"] == 0
    assert rows["palfa1@up.edu.co"]["sections"] == 1

    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    login(client, "bbeta1@up.edu.co")
    assert hired not in {r["email"] for r in client.get("/api/v1/performance/professors").get_json()}


def test_rector_fires_a_dean_and_their_account_is_blocked(client, world):
    csrf = login(client, "rector@up.edu.co")
    assert client.put(
        f"/api/v1/faculties/{world.f2.id}/dean", json={"professorId": str(world.prof_b.id)}, headers={"X-CSRF-Token": csrf}
    ).status_code == 200

    fired = client.post(f"/api/v1/people/{world.prof_b_user.id}/deactivate", headers={"X-CSRF-Token": csrf})
    assert fired.status_code == 200
    assert fired.get_json()["status"] == "disabled"

    # Fired: login is blocked, and the faculty now has no dean.
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    login_attempt = client.post("/api/v1/auth/login", json={"email": "bbeta1@up.edu.co", "password": "Clave-segura-2026"})
    assert login_attempt.status_code == 401  # generic: never reveals the account was disabled

    csrf3 = login(client, "rector@up.edu.co")
    faculty = client.get(f"/api/v1/faculties/{world.f2.id}/dean-candidates").get_json()
    assert not any(c["professorId"] == str(world.prof_b.id) for c in faculty)

    # Cannot fire twice, and cannot fire yourself.
    assert client.post(f"/api/v1/people/{world.prof_b_user.id}/deactivate", headers={"X-CSRF-Token": csrf3}).status_code == 409
    assert client.post(f"/api/v1/people/{world.rector.id}/deactivate", headers={"X-CSRF-Token": csrf3}).status_code == 409


def test_adding_subjects_never_collides_with_existing_codes(client, world):
    from app.extensions import db
    from app.models import Subject

    # A subject already using the first generated code must not break creation.
    db.session.add(Subject(university_id=world.university.id, faculty_id=world.f1.id, code="SIS-N001", name="Previa", credits=3))
    db.session.commit()
    csrf = login(client, "rector@up.edu.co")
    for name in ("Derecho Digital", "Ética de Datos"):
        response = client.post(
            f"/api/v1/programs/{world.p1.id}/curriculum",
            json={"level": 2, "name": name, "credits": 3, "isRequired": True},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 201, response.get_json()
    codes = {s["code"] for level in response.get_json()["levels"] for s in level["subjects"]}
    assert {"SIS-N002", "SIS-N003"} <= codes
