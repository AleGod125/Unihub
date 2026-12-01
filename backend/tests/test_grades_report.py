"""The student's report card: own data only, published evaluations only, honest math."""
from __future__ import annotations

from datetime import date

from app.extensions import db
from app.models import Assessment, Attendance, ClassSession, CourseSection, Enrollment, Grade
from tests.conftest import login


def _as(client, email):
    other = client.application.test_client()
    login(other, email)
    return other


def _enrollment(world, key):
    return db.session.query(Enrollment).filter_by(student_id=world.students[key].id).one()


def test_report_math_only_published_and_own_data(client, world):
    enrollment = _enrollment(world, "s1")
    section = db.session.get(CourseSection, enrollment.section_id)
    # The fixture's own assessments are unpublished: they must stay invisible.
    first = Assessment(section_id=section.id, name="Parcial 1", weight=30, is_published=True)
    db.session.add(first)
    db.session.flush()
    db.session.add(Grade(assessment_id=first.id, enrollment_id=enrollment.id, score=4.0))
    second = Assessment(section_id=section.id, name="Parcial 2", weight=70, is_published=True)
    hidden = Assessment(section_id=section.id, name="Oculto", weight=10, is_published=False)
    db.session.add_all([second, hidden])
    db.session.flush()
    db.session.add(Grade(assessment_id=hidden.id, enrollment_id=enrollment.id, score=1))
    session = db.session.query(ClassSession).filter_by(section_id=section.id).one()
    db.session.add(Attendance(section_id=section.id, enrollment_id=enrollment.id, session_id=session.id,
                              session_date=date(2026, 2, 11), status="ausente"))
    db.session.commit()

    body = _as(client, "anae1@up.edu.co").get("/api/v1/me/grades").get_json()
    assert len(body["subjects"]) == 1  # s2's enrollment is not here
    card = body["subjects"][0]
    assert card["status"] == "en_curso" and card["absences"] == 1
    assert [(a["name"], a["score"]) for a in card["assessments"]] == [("Parcial 1", 4.0), ("Parcial 2", None)]
    assert card["accumulated"] == 1.2  # 4.0 * 30 / 100; the hidden 1.0 never counts
    assert card["finalGrade"] is None and card["observation"] is None
    assert body["cumulativeAverage"] is None  # nothing finished yet


def test_finished_subject_uses_final_grade_and_feeds_the_average(client, world):
    enrollment = _enrollment(world, "s2")
    enrollment.final_grade, enrollment.passed = 2.0, False
    db.session.commit()
    body = _as(client, "betoe1@up.edu.co").get("/api/v1/me/grades").get_json()
    card = body["subjects"][0]
    assert (card["status"], card["accumulated"], card["finalGrade"], card["passed"]) == ("finalizada", 2.0, 2.0, False)
    assert body["cumulativeAverage"] == 2.0


def test_period_filter(client, world):
    s1 = _as(client, "anae1@up.edu.co")
    current = str(world.current.id)
    assert len(s1.get("/api/v1/me/grades", query_string={"periodId": current}).get_json()["subjects"]) == 1
    assert [p["code"] for p in s1.get("/api/v1/me/grades").get_json()["periods"]] == ["2026-1"]
    # A period the student never enrolled in is a 404, not an empty list.
    assert s1.get("/api/v1/me/grades", query_string={"periodId": str(world.prev.id)}).status_code == 404
    assert s1.get("/api/v1/me/grades", query_string={"periodId": "nope"}).status_code == 422


def test_only_students_can_read_it(client, world):
    assert client.get("/api/v1/me/grades").status_code == 401
    assert _as(client, "palfa1@up.edu.co").get("/api/v1/me/grades").status_code == 403
