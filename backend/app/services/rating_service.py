"""Anonymous 1–5 star ratings of professors by the students they taught.

Eligibility is checked against real enrolments (the student was in a group the
professor taught, in a period that has ended). The rating row is written
without any reference to the student; a separate receipt blocks a second
rating. Results are only shown once a professor has enough responses
(University.rating_min_responses): below that, an average would be noise and
could expose individual students in small groups.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    CourseSection,
    Enrollment,
    Professor,
    ProfessorRating,
    Program,
    RatingReceipt,
    Subject,
    University,
)
from .common import professor_person

# A student may rate during the year after a period closes.
RATING_WINDOW = timedelta(days=365)


def _eligible_rows(student_id: uuid.UUID):
    today = date.today()
    return db.session.execute(
        select(CourseSection.professor_id, AcademicPeriod, Subject.name)
        .join(Enrollment, Enrollment.section_id == CourseSection.id)
        .join(AcademicPeriod, AcademicPeriod.id == CourseSection.period_id)
        .join(Subject, Subject.id == CourseSection.subject_id)
        .where(
            Enrollment.student_id == student_id,
            Enrollment.status == "inscrito",
            CourseSection.professor_id.is_not(None),
            AcademicPeriod.ends_on < today,
            AcademicPeriod.ends_on >= today - RATING_WINDOW,
        )
    ).all()


def pending(principal: Principal) -> list[dict]:
    student_id = principal.scope.student_id
    if not student_id:
        raise Forbidden("Solo los estudiantes valoran a sus profesores.")
    done = set(
        db.session.execute(
            select(RatingReceipt.professor_id, RatingReceipt.period_id).where(RatingReceipt.student_id == student_id)
        ).all()
    )
    grouped: dict[tuple, dict] = {}
    for professor_id, period, subject in _eligible_rows(student_id):
        key = (professor_id, period.id)
        if key in done:
            continue
        entry = grouped.setdefault(
            key, {"professor": professor_person(professor_id), "period": {"id": str(period.id), "code": period.code}, "subjects": []}
        )
        if subject not in entry["subjects"]:
            entry["subjects"].append(subject)
    return sorted(grouped.values(), key=lambda e: (e["period"]["code"], e["professor"]["name"] if e["professor"] else ""), reverse=True)


def submit(principal: Principal, professor_id: uuid.UUID, period_id: uuid.UUID, stars: int) -> None:
    student_id = principal.scope.student_id
    if not student_id:
        raise Forbidden("Solo los estudiantes valoran a sus profesores.")
    if not 1 <= stars <= 5:
        raise ApiError("invalid_stars", "La valoración va de 1 a 5 estrellas.", 422)
    eligible = any(p == professor_id and per.id == period_id for p, per, _ in _eligible_rows(student_id))
    if not eligible:
        raise ApiError("not_eligible", "Solo puedes valorar a profesores que te dieron clase en un período ya terminado.", 403)
    try:
        with db.session.begin_nested():
            db.session.add(RatingReceipt(student_id=student_id, professor_id=professor_id, period_id=period_id))
            db.session.add(ProfessorRating(professor_id=professor_id, period_id=period_id, stars=stars))
            db.session.flush()
    except IntegrityError as err:
        raise ApiError("already_rated", "Ya valoraste a este profesor para ese período.", 409) from err


def _minimum(university_id: uuid.UUID) -> int:
    return int(db.session.get(University, university_id).rating_min_responses)


def summaries(university_id: uuid.UUID, professor_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict]:
    """Average and count per professor across all periods; average hidden below the minimum."""
    if not professor_ids:
        return {}
    minimum = _minimum(university_id)
    rows = db.session.execute(
        select(ProfessorRating.professor_id, func.avg(ProfessorRating.stars), func.count())
        .where(ProfessorRating.professor_id.in_(professor_ids))
        .group_by(ProfessorRating.professor_id)
    ).all()
    found = {pid: (avg, int(n)) for pid, avg, n in rows}
    result = {}
    for pid in professor_ids:
        avg, n = found.get(pid, (None, 0))
        enough = n >= minimum
        result[pid] = {"average": round(float(avg), 2) if enough and avg is not None else None, "count": n, "enough": enough, "minimum": minimum}
    return result


def _can_read(principal: Principal, professor: Professor) -> bool:
    scope = principal.scope
    if professor.university_id != principal.user.university_id:
        return False
    if scope.professor_id == professor.id and principal.can("ratings.own"):
        return True
    if not principal.can("ratings.read"):
        return False
    if scope.whole_university or professor.faculty_id in scope.faculty_ids:
        return True
    if scope.program_ids:
        teaches_here = db.session.scalar(
            select(func.count()).select_from(CourseSection).where(
                CourseSection.professor_id == professor.id, CourseSection.program_id.in_(scope.program_ids)
            )
        )
        same_faculty = db.session.scalar(
            select(func.count()).select_from(Program).where(Program.id.in_(scope.program_ids), Program.faculty_id == professor.faculty_id)
        )
        return bool(teaches_here or same_faculty)
    return False


def professor_ratings(principal: Principal, professor_id: uuid.UUID) -> dict:
    professor = db.session.get(Professor, professor_id)
    if not professor:
        raise NotFound("No existe ese profesor.")
    if not _can_read(principal, professor):
        raise Forbidden("No tienes acceso a las valoraciones de este profesor.")
    minimum = _minimum(professor.university_id)
    rows = db.session.execute(
        select(AcademicPeriod.code, AcademicPeriod.starts_on, func.avg(ProfessorRating.stars), func.count())
        .join(AcademicPeriod, AcademicPeriod.id == ProfessorRating.period_id)
        .where(ProfessorRating.professor_id == professor.id)
        .group_by(AcademicPeriod.code, AcademicPeriod.starts_on)
        .order_by(AcademicPeriod.starts_on)
    ).all()
    return {
        "professor": professor_person(professor.id),
        "overall": summaries(professor.university_id, [professor.id])[professor.id],
        "byPeriod": [
            {"period": code, "count": int(n), "average": round(float(avg), 2) if int(n) >= minimum else None, "enough": int(n) >= minimum}
            for code, _, avg, n in rows
        ],
        "note": "La valoración refleja la percepción de los estudiantes; no es una medida absoluta de calidad docente.",
    }
