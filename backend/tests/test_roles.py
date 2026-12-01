"""The four new workspaces: direction (offer), enrolment, teaching, the student's space,
ratings, communication and the dean's reports. Every test goes through HTTP, so the
backend's own authorisation is what is being checked, never the UI.
"""
from __future__ import annotations

import io
import threading
from datetime import date, time, timedelta

from sqlalchemy import select

from app.extensions import db
from app.models import (
    AcademicPeriod,
    ClassSession,
    CourseSection,
    Enrollment,
    GradeChange,
    Notification,
    ProfessorRating,
    RatingReceipt,
    RoleAssignment,
    SectionMeeting,
    Student,
)
from tests.conftest import PASSWORD, login, make_person

H = "X-CSRF-Token"


def as_user(client, email):
    """A separate browser for each person."""
    other = client.application.test_client()
    return other, login(other, email)


def _pensum_subject(world, name="Programación", program=None):
    from app.models import ProgramCurriculum, Subject

    program = program or world.p1
    subject = Subject(university_id=world.university.id, faculty_id=program.faculty_id, code=name[:3].upper() + "1",
                      name=name, credits=3)
    db.session.add(subject)
    db.session.flush()
    db.session.add(ProgramCurriculum(program_id=program.id, subject_id=subject.id, semester_level=1))
    db.session.commit()
    return str(subject.id)


def _director(world, program, email="dsis1@up.edu.co"):
    _, user = make_person(world.university, "Diana", "Sistemas", None, email)
    db.session.add(RoleAssignment(user_id=user.id, role="director", university_id=world.university.id,
                                  program_id=program.id, starts_on=date(2024, 1, 1)))
    db.session.commit()
    return user


def _open_period(world, code="2027-1"):
    period = AcademicPeriod(university_id=world.university.id, code=code, year=2027, term=1,
                            starts_on=date(2027, 2, 1), ends_on=date(2027, 6, 1), enrollment_open=True)
    db.session.add(period)
    db.session.commit()
    return period


def _section(world, period, subject_name="Cálculo", *, program=None, professor=None, capacity=40,
             slots=((1, 7, 9),), status="publicado", group="A"):
    from app.models import ProgramCurriculum, Subject

    program = program or world.p1
    subject = db.session.scalar(select(Subject).where(Subject.name == subject_name))
    if not subject:
        subject = Subject(university_id=world.university.id, faculty_id=program.faculty_id,
                          code=subject_name[:3].upper() + str(len(subject_name)), name=subject_name, credits=3)
        db.session.add(subject)
        db.session.flush()
        db.session.add(ProgramCurriculum(program_id=program.id, subject_id=subject.id, semester_level=1))
    section = CourseSection(subject_id=subject.id, period_id=period.id, program_id=program.id,
                            professor_id=(professor or world.prof_a).id, group_code=group, capacity=capacity, status=status)
    db.session.add(section)
    db.session.flush()
    for day, start, end in slots:
        db.session.add(SectionMeeting(section_id=section.id, weekday=day, starts_at=time(start), ends_at=time(end)))
    db.session.commit()
    return section


# --- Direction: academic offer ----------------------------------------------------------


def test_subject_overview_shows_who_teaches_it_this_period_and_to_whom(client, world):
    section = _section(world, world.current, "Cálculo", program=world.p1, professor=world.prof_a, slots=((2, 7, 9),))
    db.session.add(Enrollment(section_id=section.id, student_id=world.students["s1"].id))
    db.session.commit()
    subject_id = str(section.subject_id)
    url = f"/api/v1/programs/{world.p1.id}/curriculum/{subject_id}/overview?period={world.current.code}"

    login(client, "rector@up.edu.co")
    overview = client.get(url)
    assert overview.status_code == 200, overview.get_json()
    body = overview.get_json()
    assert body["subject"]["name"] == "Cálculo" and body["period"] == world.current.code
    assert len(body["groups"]) == 1
    group = body["groups"][0]
    assert group["professor"]["userId"] == str(world.prof_a_user.id)
    assert group["enrolled"] == 1 and group["capacity"] == section.capacity
    assert group["meetings"][0]["weekdayLabel"] == "Martes"

    # A dean of another faculty has no scope over this program's pénsum.
    dean_client, _ = as_user(client, "bbeta1@up.edu.co")
    forbidden = dean_client.get(url)
    assert forbidden.status_code == 403

    # A subject that exists but isn't in *this* program's pénsum: 404, not another program's data.
    other_subject = _pensum_subject(world, name="Otra asignatura", program=world.p3)
    missing = client.get(f"/api/v1/programs/{world.p1.id}/curriculum/{other_subject}/overview?period={world.current.code}")
    assert missing.status_code == 404


def test_director_builds_and_publishes_the_offer_of_their_own_program_only(client, world):
    _director(world, world.p1)
    period = _open_period(world)
    csrf = login(client, "dsis1@up.edu.co")
    subject_id = _pensum_subject(world)

    created = client.post("/api/v1/offer/sections", headers={H: csrf}, json={
        "programId": str(world.p1.id), "period": period.code, "subjectId": subject_id, "capacity": 30,
        "professorId": str(world.prof_a.id), "meetings": [{"weekday": 2, "startsAt": "07:00", "endsAt": "09:00", "room": "ING-101"}],
    })
    assert created.status_code == 201, created.get_json()
    section = created.get_json()
    assert section["status"] == "borrador" and section["groupCode"] == "A"

    published = client.post(f"/api/v1/offer/sections/{section['id']}/publish", headers={H: csrf})
    assert published.status_code == 200 and published.get_json()["status"] == "publicado"

    # Another program of another faculty: out of scope.
    other = client.post("/api/v1/offer/sections", headers={H: csrf}, json={
        "programId": str(world.p3.id), "period": period.code, "subjectId": subject_id, "capacity": 30,
    })
    assert other.status_code == 403
    offer = client.get(f"/api/v1/offer?programId={world.p1.id}&period={period.code}").get_json()
    assert offer["canManage"] is True and len(offer["sections"]) == 1


def test_offer_rejects_professor_and_room_clashes(client, world):
    _director(world, world.p1)
    period = _open_period(world)
    _section(world, period, "Física", slots=((3, 9, 11),))
    db.session.execute(
        SectionMeeting.__table__.update().values(room="ING-201")
    )
    db.session.commit()
    csrf = login(client, "dsis1@up.edu.co")
    subject_id = _pensum_subject(world)
    clash = client.post("/api/v1/offer/sections", headers={H: csrf}, json={
        "programId": str(world.p1.id), "period": period.code, "subjectId": subject_id, "capacity": 30,
        "professorId": str(world.prof_a.id), "meetings": [{"weekday": 3, "startsAt": "10:00", "endsAt": "12:00"}],
    })
    assert clash.status_code == 409
    assert "profesor" in " ".join(clash.get_json()["error"]["details"]["conflicts"])
    room = client.post("/api/v1/offer/sections", headers={H: csrf}, json={
        "programId": str(world.p1.id), "period": period.code, "subjectId": subject_id, "capacity": 30,
        "meetings": [{"weekday": 3, "startsAt": "09:30", "endsAt": "10:30", "room": "ING-201"}],
    })
    assert room.status_code == 409
    assert "aula" in " ".join(room.get_json()["error"]["details"]["conflicts"])


def test_publishing_requires_a_professor_and_a_timetable_and_deans_cannot_write_the_offer(client, world):
    _director(world, world.p1)
    period = _open_period(world)
    csrf = login(client, "dsis1@up.edu.co")
    subject_id = _pensum_subject(world)
    draft = client.post("/api/v1/offer/sections", headers={H: csrf}, json={
        "programId": str(world.p1.id), "period": period.code, "subjectId": subject_id, "capacity": 30,
    }).get_json()
    assert client.post(f"/api/v1/offer/sections/{draft['id']}/publish", headers={H: csrf}).status_code == 422
    assert client.delete(f"/api/v1/offer/sections/{draft['id']}", headers={H: csrf}).status_code == 200

    dean_client, dean = as_user(client, "bbeta1@up.edu.co")
    assert dean_client.post("/api/v1/offer/sections", headers={H: dean}, json={
        "programId": str(world.p3.id), "period": period.code, "subjectId": subject_id, "capacity": 30,
    }).status_code == 403


# --- Enrolment ------------------------------------------------------------------------------


def test_student_sees_the_published_offer_and_enrols_atomically(client, world):
    from app.models import ProgramCurriculum, Subject

    period = _open_period(world)
    # Electives, not required: lets a returning student be used here without progression ("lost"/"nivelación")
    # flagging them, which is exercised separately in test_progression.py.
    for name in ("Cálculo", "Química", "Inglés", "Ética"):
        subject = Subject(university_id=world.university.id, faculty_id=world.p1.faculty_id,
                          code=name[:3].upper() + "1", name=name, credits=3)
        db.session.add(subject)
        db.session.flush()
        db.session.add(ProgramCurriculum(program_id=world.p1.id, subject_id=subject.id, semester_level=1, is_required=False))
    db.session.commit()
    a = _section(world, period, "Cálculo", slots=((1, 7, 9),))
    b = _section(world, period, "Química", slots=((1, 8, 10),))   # clashes with Cálculo on Monday
    c = _section(world, period, "Inglés", slots=((2, 7, 9),))
    _section(world, period, "Ética", status="borrador", slots=((4, 7, 9),))
    # Dani has no history yet ("nuevo") in conftest; give him one unrelated passed subject so he isn't — that
    # path has no picker at all, the university assigns it instead (see test_progression.py).
    dani = world.students["s4"]
    other = Subject(university_id=world.university.id, faculty_id=world.p1.faculty_id, code="HIS1", name="Historia", credits=2)
    db.session.add(other)
    db.session.flush()
    other_section = CourseSection(subject_id=other.id, period_id=world.prev.id, program_id=world.p1.id, group_code="A", status="publicado")
    db.session.add(other_section)
    db.session.flush()
    db.session.add(Enrollment(section_id=other_section.id, student_id=dani.id, passed=True))
    db.session.commit()
    csrf = login(client, "danie1@up.edu.co")

    offer = client.get("/api/v1/enrollment/offer").get_json()
    names = {s["name"] for s in offer["subjects"]}
    assert offer["open"] and {"Cálculo", "Química", "Inglés"} <= names and "Ética" not in names

    check = client.post("/api/v1/enrollment/validate", headers={H: csrf}, json={"sectionIds": [str(a.id), str(b.id)]}).get_json()
    assert not check["valid"] and any("se cruzan" in p for p in check["problems"])

    bad = client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": [str(a.id), str(b.id), str(c.id)]})
    assert bad.status_code == 409
    # Nothing was written: no partial enrolment.
    assert db.session.scalar(select(Enrollment).join(CourseSection).where(CourseSection.period_id == period.id)) is None

    ok = client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": [str(a.id), str(c.id)]})
    assert ok.status_code == 201, ok.get_json()
    assert ok.get_json()["sections"] == 2
    again = client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": [str(b.id)]})
    assert again.status_code == 409
    assert db.session.scalar(select(Notification).where(Notification.kind == "matricula")) is not None


def test_enrolment_rejects_full_groups_and_groups_of_other_programs(client, world):
    period = _open_period(world)
    full = _section(world, period, "Cálculo", capacity=1)
    foreign = _section(world, period, "Anatomía", program=world.p3, professor=world.prof_b, slots=((5, 7, 9),))
    db.session.add(Enrollment(section_id=full.id, student_id=world.students["s2"].id))
    db.session.commit()
    csrf = login(client, "anae1@up.edu.co")
    full_resp = client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": [str(full.id)]})
    assert full_resp.status_code == 409 and "cupos" in " ".join(full_resp.get_json()["error"]["details"]["problems"])
    foreign_resp = client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": [str(foreign.id)]})
    assert foreign_resp.status_code == 409


def test_concurrent_enrolments_never_overbook_the_last_seat(app, world):
    period = _open_period(world)
    section = _section(world, period, "Cálculo", capacity=1)
    section_id = str(section.id)
    results = []
    barrier = threading.Barrier(2)

    def enrol(email):
        with app.app_context():
            client = app.test_client()
            csrf = login(client, email)
            barrier.wait()
            results.append(client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": [section_id]}).status_code)

    threads = [threading.Thread(target=enrol, args=(e,)) for e in ("anae1@up.edu.co", "betoe1@up.edu.co")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [201, 409]
    db.session.expire_all()
    assert db.session.scalar(select(db.func.count()).select_from(Enrollment).where(Enrollment.section_id == section.id)) == 1


# --- Teaching ---------------------------------------------------------------------------------


def _sec_a(world):
    return db.session.scalar(select(CourseSection).where(CourseSection.professor_id == world.prof_a.id))


def _sec_b(world):
    return db.session.scalar(select(CourseSection).where(CourseSection.professor_id == world.prof_b.id))


def test_professor_manages_only_their_own_groups(client, world):
    csrf = login(client, "palfa1@up.edu.co")
    mine, theirs = _sec_a(world), _sec_b(world)
    ok = client.post(f"/api/v1/sections/{mine.id}/assessments", headers={H: csrf}, json={"name": "Quiz", "weight": 0.5})
    assert ok.status_code == 422  # the existing "Corte" already weighs 100 %
    assert client.post(f"/api/v1/sections/{theirs.id}/assessments", headers={H: csrf}, json={"name": "Quiz", "weight": 10}).status_code == 403
    assert client.get(f"/api/v1/sections/{theirs.id}/gradebook").status_code == 403
    roster = client.get(f"/api/v1/sections/{mine.id}/students").get_json()
    assert {r["code"] for r in roster} == {"Cs1", "Cs2"}


def test_grades_are_validated_audited_and_never_writable_by_students(client, world):
    section = _sec_a(world)
    book = client.get(f"/api/v1/sections/{section.id}/gradebook")
    assert book.status_code == 401
    csrf = login(client, "palfa1@up.edu.co")
    book = client.get(f"/api/v1/sections/{section.id}/gradebook").get_json()
    enrollment_id = next(s["enrollmentId"] for s in book["students"] if s["code"] == "Cs2")
    # The assessment where this student already has a score: overwriting it must leave an audit row.
    assessment_id = next(iter(book["scores"][enrollment_id]))
    too_high = client.put(f"/api/v1/assessments/{assessment_id}/grades", headers={H: csrf},
                          json={"grades": [{"enrollmentId": enrollment_id, "score": 7}]})
    assert too_high.status_code == 422
    changed = client.put(f"/api/v1/assessments/{assessment_id}/grades", headers={H: csrf},
                         json={"grades": [{"enrollmentId": enrollment_id, "score": 3.4}], "reason": "Revisión del examen"})
    assert changed.status_code == 200 and changed.get_json()["changed"] == 1
    audit = db.session.scalar(select(GradeChange))
    assert float(audit.old_score) == 2.0 and float(audit.new_score) == 3.4 and audit.reason == "Revisión del examen"

    beto, student = as_user(client, "betoe1@up.edu.co")
    assert beto.put(f"/api/v1/assessments/{assessment_id}/grades", headers={H: student},
                    json={"grades": [{"enrollmentId": enrollment_id, "score": 5}]}).status_code == 403
    assert beto.get(f"/api/v1/sections/{section.id}/gradebook").status_code == 403


def test_attendance_is_recorded_per_session_without_duplicates(client, world):
    section = _sec_a(world)
    csrf = login(client, "palfa1@up.edu.co")
    # 2026-1 already ended; the existing session of 10 Feb is reused, never duplicated.
    first = client.post(f"/api/v1/sections/{section.id}/sessions", headers={H: csrf}, json={"date": "2026-02-10", "topic": "Repaso"})
    second = client.post(f"/api/v1/sections/{section.id}/sessions", headers={H: csrf}, json={"date": "2026-02-10"})
    assert first.status_code == 201 and first.get_json()["id"] == second.get_json()["id"]
    session_id = first.get_json()["id"]
    sheet = client.get(f"/api/v1/sessions/{session_id}/attendance").get_json()
    eid = sheet["students"][0]["enrollmentId"]
    put = client.put(f"/api/v1/sessions/{session_id}/attendance", headers={H: csrf}, json={"records": [{"enrollmentId": eid, "status": "tarde"}]})
    assert put.status_code == 200
    assert db.session.scalar(select(db.func.count()).select_from(ClassSession).where(ClassSession.section_id == section.id)) == 1
    assert client.post(f"/api/v1/sections/{section.id}/sessions", headers={H: csrf}, json={"date": "2099-01-01"}).status_code == 422


def test_activities_submissions_and_private_files(client, world):
    section = _sec_a(world)
    prof = login(client, "palfa1@up.edu.co")
    created = client.post(f"/api/v1/sections/{section.id}/activities", headers={H: prof}, json={
        "kind": "tarea", "title": "Taller 1", "instructions": "Resuelve", "dueAt": "2099-01-01T12:00:00Z", "maxScore": 5, "publish": True,
    })
    assert created.status_code == 201, created.get_json()
    activity_id = created.get_json()["id"]
    assert db.session.scalar(select(Notification).where(Notification.kind == "actividad")) is not None

    ana_client, ana = as_user(client, "anae1@up.edu.co")
    bad_type = ana_client.post(f"/api/v1/activities/{activity_id}/submission", headers={H: ana},
                           data={"files": (io.BytesIO(b"MZ"), "virus.exe")}, content_type="multipart/form-data")
    assert bad_type.status_code == 422
    sent = ana_client.post(f"/api/v1/activities/{activity_id}/submission", headers={H: ana},
                       data={"textAnswer": "Mi solución", "files": (io.BytesIO(b"%PDF-1.4 hola"), "solucion.pdf")},
                       content_type="multipart/form-data")
    assert sent.status_code == 201, sent.get_json()
    file_id = sent.get_json()["files"][0]["id"]
    assert ana_client.get(f"/api/v1/files/{file_id}").status_code == 200

    # A classmate cannot read it, even knowing its id.
    beto, _ = as_user(client, "betoe1@up.edu.co")
    assert beto.get(f"/api/v1/files/{file_id}").status_code == 403
    # A student of another group cannot even see the activity.
    caro, _ = as_user(client, "caroe1@up.edu.co")
    assert caro.get(f"/api/v1/activities/{activity_id}").status_code == 403

    assert client.get(f"/api/v1/files/{file_id}").status_code == 200
    subs = client.get(f"/api/v1/activities/{activity_id}/submissions").get_json()
    submission_id = next(s["submission"]["id"] for s in subs["students"] if s["submission"])
    reviewed = client.patch(f"/api/v1/submissions/{submission_id}", headers={H: prof}, json={"score": 4.5, "feedback": "Bien"})
    assert reviewed.status_code == 200 and reviewed.get_json()["status"] == "revisada"


def test_video_rooms_are_real_links_students_can_join(client, world):
    section = _sec_a(world)
    csrf = login(client, "palfa1@up.edu.co")
    link = client.post(f"/api/v1/sections/{section.id}/meetings", headers={H: csrf}, json={
        "title": "Asesoría", "startsAt": "2099-01-01T15:00:00Z", "mode": "enlace", "joinUrl": "https://ejemplo.edu.co/sala"})
    assert link.status_code == 201
    # "enlace" without a real URL is still rejected; "integrada" needs none: UniHub makes the room.
    assert client.post(f"/api/v1/sections/{section.id}/meetings", headers={H: csrf}, json={
        "title": "Asesoría", "startsAt": "2099-01-01T15:00:00Z", "mode": "enlace"}).status_code == 422
    room = client.post(f"/api/v1/sections/{section.id}/meetings", headers={H: csrf}, json={
        "title": "Repaso", "startsAt": "2099-01-01T15:00:00Z", "mode": "integrada"})
    assert room.status_code == 201 and room.get_json()["joinUrl"] == f"/sala/{room.get_json()['id']}"

    live = client.post(f"/api/v1/sections/{section.id}/meetings/now", headers={H: csrf})
    assert live.status_code == 201
    other = client.post(f"/api/v1/sections/{section.id}/meetings/now", headers={H: csrf}).get_json()
    assert live.get_json()["joinUrl"] != other["joinUrl"] and live.get_json()["title"].startswith("Clase en vivo")

    ana_client, ana = as_user(client, "anae1@up.edu.co")
    joined = {m["joinUrl"] for m in ana_client.get(f"/api/v1/sections/{section.id}/meetings").get_json()}
    assert live.get_json()["joinUrl"] in joined
    assert ana_client.post(f"/api/v1/sections/{section.id}/meetings/now", headers={H: ana}).status_code == 403


def test_activities_belong_to_a_corte_or_to_general(client, world):
    section = _sec_a(world)
    csrf = login(client, "palfa1@up.edu.co")
    made = client.post(f"/api/v1/sections/{section.id}/activities", headers={H: csrf}, json={
        "kind": "tarea", "title": "Taller del primer corte", "cut": 1, "publish": True})
    assert made.status_code == 201 and made.get_json()["cut"] == 1
    general = client.post(f"/api/v1/sections/{section.id}/activities", headers={H: csrf}, json={
        "kind": "material", "title": "Presentación del profesor", "publish": True})
    assert general.get_json()["cut"] is None
    assert client.post(f"/api/v1/sections/{section.id}/activities", headers={H: csrf}, json={
        "kind": "tarea", "title": "Corte inexistente", "cut": 4}).status_code == 422

    moved = client.patch(f"/api/v1/activities/{made.get_json()['id']}", headers={H: csrf}, json={"cut": 3})
    assert moved.get_json()["cut"] == 3
    back = client.patch(f"/api/v1/activities/{made.get_json()['id']}", headers={H: csrf}, json={"cut": None})
    assert back.get_json()["cut"] is None

    ana_client, _ = as_user(client, "anae1@up.edu.co")
    seen = {a["title"]: a["cut"] for a in ana_client.get(f"/api/v1/sections/{section.id}/activities").get_json()}
    assert seen["Presentación del profesor"] is None


def test_student_dashboard_keeps_overdue_work_and_the_class_that_is_live(client, world):
    section = _sec_a(world)
    prof = login(client, "palfa1@up.edu.co")
    client.post(f"/api/v1/sections/{section.id}/activities", headers={H: prof}, json={
        "kind": "tarea", "title": "Taller vencido", "dueAt": "2020-01-01T12:00:00Z", "cut": 1, "publish": True})
    client.post(f"/api/v1/sections/{section.id}/meetings/now", headers={H: prof})
    ana_client, _ = as_user(client, "anae1@up.edu.co")
    dashboard = ana_client.get("/api/v1/me/student/dashboard").get_json()
    assert "Taller vencido" in [a["title"] for a in dashboard["pendingActivities"]]
    assert any(m["title"].startswith("Clase en vivo") for m in dashboard["upcomingMeetings"])


# --- The student's space ---------------------------------------------------------------------


def test_student_reads_only_their_own_records(client, world):
    login(client, "anae1@up.edu.co")
    mine, other = _sec_a(world), _sec_b(world)
    dashboard = client.get("/api/v1/me/student/dashboard")
    assert dashboard.status_code == 200
    space = client.get(f"/api/v1/me/courses/{mine.id}")
    assert space.status_code == 200 and space.get_json()["section"]["subject"]["name"] == "Algoritmos"
    assert client.get(f"/api/v1/me/courses/{other.id}").status_code == 403
    assert client.get(f"/api/v1/sections/{mine.id}/students").status_code == 403
    history = client.get("/api/v1/me/history").get_json()
    assert history and history[0]["subjects"]
    assert client.get("/api/v1/me/progress").status_code == 200
    assert client.get("/api/v1/finance/overview").status_code == 403


# --- Ratings ----------------------------------------------------------------------------------------


def test_ratings_are_eligible_unique_and_anonymous(client, world):
    csrf = login(client, "anae1@up.edu.co")
    pending = client.get("/api/v1/ratings/pending").get_json()
    assert [p["professor"]["name"] for p in pending] == ["Pedro Alfa"]
    period_id = pending[0]["period"]["id"]
    ok = client.post("/api/v1/ratings", headers={H: csrf}, json={"professorId": str(world.prof_a.id), "periodId": period_id, "stars": 5})
    assert ok.status_code == 201
    dup = client.post("/api/v1/ratings", headers={H: csrf}, json={"professorId": str(world.prof_a.id), "periodId": period_id, "stars": 1})
    assert dup.status_code == 409
    never_taught = client.post("/api/v1/ratings", headers={H: csrf}, json={"professorId": str(world.prof_b.id), "periodId": period_id, "stars": 1})
    assert never_taught.status_code == 403

    # The stored rating carries no trace of the student.
    assert "student_id" not in ProfessorRating.__table__.columns
    assert db.session.scalar(select(db.func.count()).select_from(RatingReceipt)) == 1

    prof, _ = as_user(client, "palfa1@up.edu.co")
    mine = prof.get(f"/api/v1/ratings/professors/{world.prof_a.id}").get_json()
    # One rating is below the institution's minimum: no average is shown.
    assert mine["overall"] == {"average": None, "count": 1, "enough": False, "minimum": 5}
    assert "anae1" not in str(mine)
    assert prof.get(f"/api/v1/ratings/professors/{world.prof_b.id}").status_code == 403


# --- Communication ------------------------------------------------------------------------------


def test_conversations_follow_the_policy_and_stay_private(client, world):
    csrf = login(client, "anae1@up.edu.co")
    contacts = client.get("/api/v1/contacts?q=alfa").get_json()
    assert [c["email"] for c in contacts] == ["palfa1@up.edu.co"]
    assert client.get("/api/v1/contacts?q=rector").get_json() == []
    assert client.post("/api/v1/conversations", headers={H: csrf}, json={"userId": str(world.rector.id)}).status_code == 403

    conv = client.post("/api/v1/conversations", headers={H: csrf}, json={"userId": str(world.prof_a_user.id)}).get_json()
    sent = client.post(f"/api/v1/conversations/{conv['id']}/messages", headers={H: csrf}, json={"body": "Profe, una duda"})
    assert sent.status_code == 201

    caro, _ = as_user(client, "caroe1@up.edu.co")
    assert caro.get(f"/api/v1/conversations/{conv['id']}/messages").status_code == 404
    assert caro.get(f"/api/v1/sections/{_sec_a(world).id}/conversation").status_code == 403

    prof, _ = as_user(client, "palfa1@up.edu.co")
    thread = prof.get(f"/api/v1/conversations/{conv['id']}/messages").get_json()
    assert thread["messages"][0]["body"] == "Profe, una duda"
    group = prof.get(f"/api/v1/sections/{_sec_a(world).id}/conversation").get_json()
    assert group["kind"] == "grupo" and group["memberCount"] == 3


# --- Dean ------------------------------------------------------------------------------------------


def test_dean_reports_stay_inside_the_faculty(client, world):
    login(client, "bbeta1@up.edu.co")
    s3, s1 = world.students["s3"], world.students["s1"]
    assert client.get(f"/api/v1/reports/students/{s3.id}?period=2026-1").status_code == 200
    assert client.get(f"/api/v1/reports/students/{s1.id}?period=2026-1").status_code == 404
    professors = client.get("/api/v1/reports/professors?period=2026-1").get_json()
    assert [p["name"] for p in professors] == ["Berta Beta"]
    assert client.get(f"/api/v1/reports/programs/{world.p3.id}/insights?period=2026-1").status_code == 200
    assert client.get(f"/api/v1/reports/programs/{world.p1.id}/insights?period=2026-1").status_code == 404
    assert client.get(f"/api/v1/reports/faculties/{world.f2.id}/directors").status_code == 200
    assert client.get("/api/v1/finance/overview").status_code == 200  # scoped to their faculty
    assert client.get("/api/v1/alerts?period=2026-1").status_code == 200


def test_rector_opens_and_closes_enrolment(client, world):
    csrf = login(client, "rector@up.edu.co")
    created = client.post("/api/v1/periods", headers={H: csrf}, json={"code": "2027-1"})
    assert created.status_code == 201
    opened = client.patch("/api/v1/periods/2027-1", headers={H: csrf}, json={"enrollmentOpen": True})
    assert opened.get_json()["enrollmentOpen"] is True
    dean_client, dean = as_user(client, "bbeta1@up.edu.co")
    assert dean_client.patch("/api/v1/periods/2027-1", headers={H: dean}, json={"enrollmentOpen": False}).status_code == 403
