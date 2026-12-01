"""Academic progression gates the semester enrolment: promovido, nivelación (extra charge), repite and nuevo."""
from __future__ import annotations

from sqlalchemy import select

from app.extensions import db
from app.models import CourseSection, Enrollment, ProgramCurriculum, Student, StudentCharge, Subject
from tests.conftest import login
from tests.test_roles import H, _open_period, _section, as_user

NIVELACION_PRICE = 150_000


def _subject(world, name, level, required=True):
    subject = Subject(university_id=world.university.id, faculty_id=world.p1.faculty_id, code=name[:3].upper() + str(level),
                      name=name, credits=3)
    db.session.add(subject)
    db.session.flush()
    db.session.add(ProgramCurriculum(program_id=world.p1.id, subject_id=subject.id, semester_level=level, is_required=required))
    db.session.commit()
    return subject


def _past(world, student, subject, passed):
    """An earlier attempt: passed True / False (failed) / None (still in progress)."""
    section = CourseSection(subject_id=subject.id, period_id=world.prev.id, program_id=world.p1.id, group_code="A", status="publicado")
    db.session.add(section)
    db.session.flush()
    db.session.add(Enrollment(section_id=section.id, student_id=student.id, passed=passed))
    db.session.commit()


def _setup(world):
    """Ana (level 2) studies Sistemas: L1 Cálculo/Química/Inglés, L2 Física, L3 Estadística, L4 Seminario, all offered in 2027-1."""
    period = _open_period(world)
    subjects = {n: _subject(world, n, lvl) for n, lvl in (("Cálculo", 1), ("Química", 1), ("Inglés", 1), ("Física", 2),
                                                          ("Estadística", 3), ("Seminario", 4))}
    sections = {n: _section(world, period, n, slots=((day, 7, 9),)) for day, n in enumerate(subjects, start=1)}
    return period, subjects, sections


def _ids(sections, *names):
    return [str(sections[n].id) for n in names]


def _validate(client, csrf, ids):
    return client.post("/api/v1/enrollment/validate", headers={H: csrf}, json={"sectionIds": ids}).get_json()


def test_promovido_may_enrol_one_level_up_and_advances_without_an_extra_charge(client, world):
    _, subjects, sections = _setup(world)
    ana = world.students["s1"]
    for n in ("Cálculo", "Química", "Inglés", "Física"):
        _past(world, ana, subjects[n], True)
    csrf = login(client, "anae1@up.edu.co")

    standing = client.get("/api/v1/me/enrollment/standing").get_json()
    assert standing["standing"] == "promovido" and standing["canAdvance"] and standing["lost"] == []
    assert standing["level"] == 2 and standing["nextLevel"] == 3 and standing["extraAmount"] == 0
    assert {s["status"] for s in standing["subjects"]} == {"aprobada"}

    offer = client.get("/api/v1/enrollment/offer").get_json()
    names = {s["name"] for s in offer["subjects"]}
    assert "Estadística" in names and "Seminario" not in names   # level 4 is two levels up

    blocked = _validate(client, csrf, _ids(sections, "Seminario"))
    assert not blocked["valid"] and any("nivel 4" in p for p in blocked["problems"])

    ok = client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": _ids(sections, "Estadística")})
    assert ok.status_code == 201, ok.get_json()
    assert ok.get_json()["level"] == 3 and ok.get_json()["extraAmount"] == 0
    assert db.session.scalar(select(StudentCharge).where(StudentCharge.concept == "nivelacion")) is None
    db.session.expire_all()
    assert db.session.get(Student, ana.id).current_level == 3


def test_nivelacion_requires_the_lost_subjects_and_bills_the_extra_once(client, world):
    _, subjects, sections = _setup(world)
    ana = world.students["s1"]
    _past(world, ana, subjects["Cálculo"], True)
    _past(world, ana, subjects["Física"], True)
    _past(world, ana, subjects["Química"], False)      # failed; Inglés was never taken
    csrf = login(client, "anae1@up.edu.co")

    standing = client.get("/api/v1/me/enrollment/standing").get_json()
    assert standing["standing"] == "nivelacion" and standing["canAdvance"]
    assert {r["name"] for r in standing["lost"]} == {"Química", "Inglés"}
    status = {r["name"]: r["status"] for r in standing["subjects"]}
    assert status["Química"] == "perdida" and status["Inglés"] == "sin_cursar" and status["Cálculo"] == "aprobada"
    assert standing["maxNivelacion"] == 2 and standing["pricePerCredit"] == NIVELACION_PRICE
    assert standing["extraAmount"] == 2 * 3 * NIVELACION_PRICE   # six credits

    offer = client.get("/api/v1/enrollment/offer").get_json()
    lost_in_offer = {s["name"] for s in offer["subjects"] if s["lost"]}
    assert lost_in_offer == {"Química", "Inglés"} and offer["allowedLevel"] == 3

    check = _validate(client, csrf, _ids(sections, "Estadística"))
    assert not check["valid"] and check["extraAmount"] == 6 * NIVELACION_PRICE
    assert any("Química" in p and "nivelación exige" in p for p in check["problems"])
    assert client.post("/api/v1/enrollment/confirm", headers={H: csrf},
                       json={"sectionIds": _ids(sections, "Química", "Estadística")}).status_code == 409

    ok = client.post("/api/v1/enrollment/confirm", headers={H: csrf},
                     json={"sectionIds": _ids(sections, "Química", "Inglés", "Estadística")})
    assert ok.status_code == 201, ok.get_json()
    charge = db.session.scalar(select(StudentCharge).where(StudentCharge.student_id == ana.id, StudentCharge.concept == "nivelacion"))
    assert charge.net_amount == charge.gross_amount == 6 * NIVELACION_PRICE and charge.status == "pendiente"
    assert client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": _ids(sections, "Física")}).status_code == 409
    db.session.expire_all()
    assert db.session.scalars(select(StudentCharge).where(StudentCharge.concept == "nivelacion")).all() == [charge]
    assert db.session.get(Student, ana.id).current_level == 3


def test_repite_cannot_advance_and_must_retake_everything_lost(client, world):
    _, subjects, sections = _setup(world)
    ana = world.students["s1"]
    _past(world, ana, subjects["Cálculo"], False)       # Cálculo failed; Química, Inglés and Física never taken: 4 lost
    csrf = login(client, "anae1@up.edu.co")

    standing = client.get("/api/v1/me/enrollment/standing").get_json()
    assert standing["standing"] == "repite" and not standing["canAdvance"] and len(standing["lost"]) == 4
    assert standing["allowedLevel"] == 2 and standing["extraAmount"] == 0
    by_name = {s["name"]: s for s in standing["subjects"]}
    assert by_name["Cálculo"]["status"] == "perdida" and "finalGrade" not in by_name["Cálculo"]   # took it, failed; no grades here
    assert by_name["Física"]["status"] == "sin_cursar"                                             # never took it

    offer = client.get("/api/v1/enrollment/offer").get_json()
    assert "Estadística" not in {s["name"] for s in offer["subjects"]}

    check = _validate(client, csrf, _ids(sections, "Estadística"))
    assert any("repetición" in p and "nivel 2" in p for p in check["problems"])
    assert any("Te falta matricular" in p for p in check["problems"])

    ok = client.post("/api/v1/enrollment/confirm", headers={H: csrf},
                     json={"sectionIds": _ids(sections, "Cálculo", "Química", "Inglés", "Física")})
    assert ok.status_code == 201, ok.get_json()
    assert db.session.scalar(select(StudentCharge).where(StudentCharge.concept == "nivelacion")) is None
    db.session.expire_all()
    assert db.session.get(Student, ana.id).current_level == 2


def test_a_new_student_only_sees_level_one_and_has_nothing_lost(client, world):
    _, _, sections = _setup(world)
    csrf = login(client, "danie1@up.edu.co")        # no enrolments at all

    standing = client.get("/api/v1/me/enrollment/standing").get_json()
    assert standing["standing"] == "nuevo" and standing["lost"] == [] and standing["subjects"] == []
    assert standing["allowedLevel"] == 1 and standing["lastPeriod"] is None

    check = _validate(client, csrf, _ids(sections, "Física"))
    assert not check["valid"] and check["standing"] == "nuevo"


def test_a_new_student_does_not_pick_their_first_schedule_the_university_assigns_it(client, world):
    """First enrolment ever ('nuevo'): no picker, and sectionIds the client sends are ignored — the
    university assigns one group per required level-1 subject. From the second enrolment on (any history
    at all) the student chooses their own groups, covered by the other tests in this file."""
    _, subjects, sections = _setup(world)
    dani = world.students["s4"]
    csrf = login(client, "danie1@up.edu.co")

    offer = client.get("/api/v1/enrollment/offer").get_json()
    assert offer["subjects"] == [] and offer["standing"] == "nuevo" and offer["autoAssigned"] is True

    # Whatever is sent (even a level-2 subject the student isn't allowed) makes no difference: ignored.
    ok = client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": _ids(sections, "Física")})
    assert ok.status_code == 201, ok.get_json()
    body = ok.get_json()
    assert body["sections"] == 3 and body["autoAssigned"] is True   # one per level-1 required subject

    db.session.expire_all()
    enrolled = set(
        db.session.scalars(
            select(Subject.name)
            .join(CourseSection, CourseSection.subject_id == Subject.id)
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .where(Enrollment.student_id == dani.id)
        )
    )
    assert enrolled == {"Cálculo", "Química", "Inglés"}

    # One confirmation only, same as everyone else.
    assert client.post("/api/v1/enrollment/confirm", headers={H: csrf}, json={"sectionIds": []}).status_code == 409

    # Regression: right after auto-assigning, the enrolment sits in the same still-open period being
    # evaluated. Revisiting standing() must read those as "pendiente" (in progress), not "perdida" —
    # confirming does not retroactively make the student look like they failed what they just enrolled in.
    # (Dani's base fixture level is 2, so level-2 "Física" — never offered to him — is still genuinely
    # lost; that is unrelated to this fix and not what is being checked here.)
    standing = client.get("/api/v1/me/enrollment/standing").get_json()
    status_by_name = {s["name"]: s["status"] for s in standing["subjects"]}
    assert status_by_name["Cálculo"] == "pendiente"
    assert status_by_name["Química"] == "pendiente"
    assert status_by_name["Inglés"] == "pendiente"
    assert {"Cálculo", "Química", "Inglés"}.isdisjoint({r["name"] for r in standing["lost"]})


def test_standing_is_for_students_only(client, world):
    assert client.get("/api/v1/me/enrollment/standing").status_code == 401
    professor, _ = as_user(client, "palfa1@up.edu.co")
    assert professor.get("/api/v1/me/enrollment/standing").status_code == 403


def test_prior_history_is_credited_not_pending(client, world):
    """A student whose first recorded semester is 3: levels 1-2 never taken are credited; a failed level-1 subject and a level-3 hole still count."""
    from app.models import StudentPeriodRecord

    _, subjects, sections = _setup(world)
    _subject(world, "Redes", 3)
    ana = world.students["s1"]
    db.session.query(StudentPeriodRecord).filter_by(student_id=ana.id).update({"semester_level": 3})
    ana.current_level = 4
    db.session.commit()
    _past(world, ana, subjects["Cálculo"], False)       # taken and failed at level 1: still lost
    for n in ("Física", "Estadística"):                  # levels 2 and 3: passed
        _past(world, ana, subjects[n], True)
    csrf = login(client, "anae1@up.edu.co")

    standing = client.get("/api/v1/me/enrollment/standing").get_json()
    # Química and Inglés (level 1, never taken) are credited; Redes (level 3) and Seminario (level 4), never taken, are real holes.
    assert standing["credited"] == 2
    assert {r["name"]: r["status"] for r in standing["lost"]} == {"Cálculo": "perdida", "Redes": "sin_cursar", "Seminario": "sin_cursar"}
    assert standing["standing"] == "repite"

    # Credited subjects are not offered again, and a credited group cannot be chosen.
    offer = client.get("/api/v1/enrollment/offer").get_json()
    offered = {s["name"] for s in offer["subjects"]}
    assert "Química" not in offered and "Inglés" not in offered
    assert {"Cálculo", "Seminario"} <= offered
    check = _validate(client, csrf, _ids(sections, "Química"))
    assert check["valid"] is False and "Ya aprobaste Química." in check["problems"]
