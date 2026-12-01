"""Tests run against a real PostgreSQL database (`<POSTGRES_DB>_test`).

    docker compose run --rm -e RUN_MIGRATIONS=false -e UNIHUB_ENV=testing api pytest
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text

from app import create_app
from app.auth.passwords import hash_secret
from app.extensions import db
from app.models import (
    AcademicPeriod,
    Assessment,
    Attendance,
    ClassSession,
    CourseSection,
    Enrollment,
    Faculty,
    Grade,
    Professor,
    Profile,
    Program,
    RoleAssignment,
    Student,
    StudentPeriodRecord,
    Subject,
    University,
    User,
)

PASSWORD = "Clave-segura-2026"


@pytest.fixture(scope="session")
def app():
    app = create_app("testing")
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture(autouse=True)
def clean_db(app):
    with app.app_context():
        yield
        db.session.rollback()
        tables = ", ".join(f'"{t.name}"' for t in db.metadata.sorted_tables)
        db.session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        db.session.commit()


@pytest.fixture()
def client(app):
    return app.test_client()


def make_person(university, given, first, second, email, *, status="active", password=PASSWORD, code_hash=None):
    profile = Profile(university_id=university.id, given_names=given, first_surname=first, second_surname=second,
                      document_number=str(uuid.uuid4().int)[:10])
    db.session.add(profile)
    db.session.flush()
    user = User(university_id=university.id, profile_id=profile.id, email=email, status=status,
                password_hash=hash_secret(password) if status == "active" else None,
                activation_code_hash=code_hash,
                activation_expires_at=datetime.now(timezone.utc) + timedelta(days=5) if code_hash else None)
    db.session.add(user)
    db.session.flush()
    return profile, user


class World:
    """Small but complete institution with known numbers."""


@pytest.fixture()
def world(app):
    w = World()
    u = University(name="Universidad de Pruebas", short_name="UP", email_domain="up.edu.co")
    db.session.add(u)
    db.session.flush()
    w.university = u
    w.prev = AcademicPeriod(university_id=u.id, code="2025-2", year=2025, term=2, starts_on=date(2025, 8, 1), ends_on=date(2025, 12, 1))
    w.current = AcademicPeriod(university_id=u.id, code="2026-1", year=2026, term=1, starts_on=date(2026, 2, 1), ends_on=date(2026, 6, 1), is_current=True)
    db.session.add_all([w.prev, w.current])
    w.f1 = Faculty(university_id=u.id, name="Ingeniería", code="ING")
    w.f2 = Faculty(university_id=u.id, name="Salud", code="SAL")
    db.session.add_all([w.f1, w.f2])
    db.session.flush()
    w.p1 = Program(faculty_id=w.f1.id, name="Sistemas", code="SIS", duration_semesters=10)
    w.p2 = Program(faculty_id=w.f1.id, name="Industrial", code="IND", duration_semesters=10)
    w.p3 = Program(faculty_id=w.f2.id, name="Enfermería", code="ENF", duration_semesters=8)
    db.session.add_all([w.p1, w.p2, w.p3])
    db.session.flush()

    today = date(2024, 1, 1)
    _, w.rector = make_person(u, "Rosa", "Rector", None, "rector@up.edu.co")
    db.session.add(RoleAssignment(user_id=w.rector.id, role="rector", university_id=u.id, starts_on=today))

    prof_a_profile, w.prof_a_user = make_person(u, "Pedro", "Alfa", None, "palfa1@up.edu.co")
    prof_b_profile, w.prof_b_user = make_person(u, "Berta", "Beta", None, "bbeta1@up.edu.co")
    w.prof_a = Professor(university_id=u.id, profile_id=prof_a_profile.id, faculty_id=w.f1.id, academic_degree="maestria", hired_on=today)
    w.prof_b = Professor(university_id=u.id, profile_id=prof_b_profile.id, faculty_id=w.f2.id, academic_degree="doctorado", hired_on=today)
    db.session.add_all([w.prof_a, w.prof_b])
    db.session.add(RoleAssignment(user_id=w.prof_a_user.id, role="profesor", university_id=u.id, starts_on=today))
    db.session.add(RoleAssignment(user_id=w.prof_b_user.id, role="profesor", university_id=u.id, starts_on=today))
    # Berta is also dean of Salud.
    db.session.add(RoleAssignment(user_id=w.prof_b_user.id, role="decano", university_id=u.id, faculty_id=w.f2.id, starts_on=today))

    w.students = {}
    for key, program, given in (("s1", w.p1, "Ana"), ("s2", w.p1, "Beto"), ("s3", w.p3, "Caro"), ("s4", w.p1, "Dani")):
        profile, user = make_person(u, given, "Estudiante", None, f"{given.lower()}e1@up.edu.co")
        student = Student(university_id=u.id, profile_id=profile.id, program_id=program.id, student_code=f"C{key}",
                          entry_period_id=w.prev.id, current_level=2)
        db.session.add(student)
        db.session.add(RoleAssignment(user_id=user.id, role="estudiante", university_id=u.id, starts_on=today))
        db.session.flush()
        w.students[key] = student

    # Previous period: s1–s4 active. Current: s1–s3 active; s4 left (desertion in Sistemas).
    for key in ("s1", "s2", "s3", "s4"):
        s = w.students[key]
        db.session.add(StudentPeriodRecord(student_id=s.id, period_id=w.prev.id, program_id=s.program_id, semester_level=1, status="activo", is_new=True))
    for key in ("s1", "s2", "s3"):
        s = w.students[key]
        db.session.add(StudentPeriodRecord(student_id=s.id, period_id=w.current.id, program_id=s.program_id, semester_level=2, status="activo"))

    # Current period: Pedro teaches s1 and s2 in Sistemas; Berta teaches s3.
    subject = Subject(university_id=u.id, faculty_id=w.f1.id, code="SIS101", name="Algoritmos", credits=3)
    subject2 = Subject(university_id=u.id, faculty_id=w.f2.id, code="ENF101", name="Fundamentos", credits=3)
    db.session.add_all([subject, subject2])
    db.session.flush()
    sec_a = CourseSection(subject_id=subject.id, period_id=w.current.id, program_id=w.p1.id, professor_id=w.prof_a.id, group_code="A")
    sec_b = CourseSection(subject_id=subject2.id, period_id=w.current.id, program_id=w.p3.id, professor_id=w.prof_b.id, group_code="A")
    db.session.add_all([sec_a, sec_b])
    db.session.flush()
    for section, key, score in ((sec_a, "s1", 4.0), (sec_a, "s2", 2.0), (sec_b, "s3", 3.5)):
        enrollment = Enrollment(section_id=section.id, student_id=w.students[key].id)
        assessment = Assessment(section_id=section.id, name="Corte", weight=100)
        db.session.add_all([enrollment, assessment])
        db.session.flush()
        db.session.add(Grade(assessment_id=assessment.id, enrollment_id=enrollment.id, score=score))
        session = db.session.scalar(
            select(ClassSession).where(ClassSession.section_id == section.id, ClassSession.session_date == date(2026, 2, 10))
        )
        if not session:
            session = ClassSession(section_id=section.id, session_date=date(2026, 2, 10))
            db.session.add(session)
            db.session.flush()
        db.session.add(Attendance(section_id=section.id, enrollment_id=enrollment.id, session_id=session.id,
                                  session_date=date(2026, 2, 10), status="presente"))
    db.session.commit()
    return w


def login(client, email: str, password: str = PASSWORD) -> str:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.get_json()
    return client.get_cookie("unihub_csrf", path="/").value
