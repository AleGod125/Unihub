from tests.conftest import login


def test_university_overview_compares_with_previous_period(client, world):
    login(client, "rector@up.edu.co")
    body = client.get("/api/v1/metrics/overview").get_json()
    assert body["period"] == "2026-1" and body["previousPeriod"] == "2025-2"
    assert body["students"] == {"value": 3, "previous": 4, "change": -25.0, "changeKind": "percent"}
    # 1 of the 4 students active in 2025-2 did not continue.
    assert body["desertionRate"]["value"] == 25.0
    assert body["retentionRate"]["value"] == 75.0
    assert body["facultyCount"] == 2 and body["programCount"] == 3
    # Grades 4.0, 2.0, 3.5 → average 3.17; two of three passing.
    assert body["averageGrade"]["value"] == 3.17
    assert body["approvalRate"]["value"] == 66.7
    assert body["attendanceRate"]["value"] == 100.0
    assert [p["period"] for p in body["evolution"]] == ["2025-2", "2026-1"]


def test_faculty_and_program_metrics_are_scoped_to_the_unit(client, world):
    login(client, "rector@up.edu.co")
    faculty = client.get(f"/api/v1/metrics/faculties/{world.f1.id}").get_json()
    assert faculty["students"]["value"] == 2
    assert faculty["desertionRate"]["value"] == 33.3
    assert {p["code"] for p in faculty["programs"]} == {"SIS", "IND"}
    program = client.get(f"/api/v1/metrics/programs/{world.p3.id}").get_json()
    assert program["students"]["value"] == 1
    assert program["averageGrade"]["value"] == 3.5


def test_unknown_period_is_a_404(client, world):
    login(client, "rector@up.edu.co")
    assert client.get("/api/v1/metrics/overview?period=1999-1").status_code == 404


def test_only_one_current_period_per_university(world):
    import pytest
    from sqlalchemy.exc import IntegrityError

    from app.extensions import db

    world.prev.is_current = True
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_finance_counts_distinct_students_and_uses_the_period_program(client, world):
    from datetime import date

    from app.extensions import db
    from app.models import StudentCharge

    for key in ("s1", "s3"):
        db.session.add(StudentCharge(student_id=world.students[key].id, period_id=world.current.id, concept="matricula",
                                     gross_amount=1000, discount_amount=0, net_amount=1000, due_on=date(2026, 2, 15)))
    db.session.add(StudentCharge(student_id=world.students["s1"].id, period_id=world.current.id, concept="carnet",
                                 gross_amount=50, discount_amount=0, net_amount=50, due_on=date(2026, 2, 15)))
    db.session.commit()
    login(client, "rector@up.edu.co")
    body = client.get("/api/v1/finance/overview").get_json()
    assert body["studentsBilled"] == 2
    assert body["billed"]["value"] == 2050
    assert {f["name"]: f["billed"] for f in body["byFaculty"]} == {"Ingeniería": 1050, "Salud": 1000}


def test_finance_charges_lists_per_student_invoices_with_payment_status(client, world):
    from datetime import date

    from app.extensions import db
    from app.models import Payment, StudentCharge

    paid = StudentCharge(student_id=world.students["s1"].id, period_id=world.current.id, concept="matricula",
                        gross_amount=1000, discount_amount=0, net_amount=1000, due_on=date(2026, 2, 15), status="pagado")
    partial = StudentCharge(student_id=world.students["s2"].id, period_id=world.current.id, concept="matricula",
                            gross_amount=1000, discount_amount=0, net_amount=1000, due_on=date(2026, 2, 15), status="parcial")
    pending = StudentCharge(student_id=world.students["s3"].id, period_id=world.current.id, concept="matricula",
                            gross_amount=1000, discount_amount=0, net_amount=1000, due_on=date(2026, 2, 15), status="pendiente")
    db.session.add_all([paid, partial, pending])
    db.session.flush()
    db.session.add_all([Payment(charge_id=paid.id, amount=1000, paid_on=date(2026, 2, 10), method="transferencia"),
                        Payment(charge_id=partial.id, amount=400, paid_on=date(2026, 2, 12), method="tarjeta")])
    db.session.commit()

    csrf = login(client, "rector@up.edu.co")
    body = client.get("/api/v1/finance/charges").get_json()
    assert body["total"] == 3
    by_status = {row["status"]: row for row in body["items"]}
    assert by_status["pagado"]["paidAmount"] == 1000
    assert by_status["parcial"]["paidAmount"] == 400
    assert by_status["pendiente"]["paidAmount"] == 0

    only_pending = client.get("/api/v1/finance/charges?status=pendiente").get_json()
    assert only_pending["total"] == 1 and only_pending["items"][0]["studentCode"] == world.students["s3"].student_code

    bad_status = client.get("/api/v1/finance/charges?status=anulada")
    assert bad_status.status_code == 422

    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    login(client, "palfa1@up.edu.co")  # professor, no finance access
    assert client.get("/api/v1/finance/charges").status_code == 403
