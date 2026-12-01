"""Faculties: listing with metrics, creation, edits and dean appointments."""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden, NotFound
from ..extensions import db
from ..models import AcademicPeriod, Faculty, Professor, Profile, Program, RoleAssignment, User
from . import metrics_service as metrics
from .codes import unique_faculty_code
from .periods import previous_period
from .serializers import person


def get_faculty(principal: Principal, faculty_id: uuid.UUID) -> Faculty:
    faculty = db.session.get(Faculty, faculty_id)
    if not faculty or faculty.university_id != principal.user.university_id:
        raise NotFound("No existe esa facultad.")
    if not principal.scope.allows_faculty(faculty):
        raise Forbidden()
    return faculty


def current_dean(faculty_id: uuid.UUID) -> tuple[Profile, User] | None:
    row = db.session.execute(
        select(Profile, User)
        .join(User, User.profile_id == Profile.id)
        .join(RoleAssignment, RoleAssignment.user_id == User.id)
        .where(RoleAssignment.role == "decano", RoleAssignment.faculty_id == faculty_id, RoleAssignment.ends_on.is_(None))
    ).first()
    return (row[0], row[1]) if row else None


def faculty_summary(faculty: Faculty, period: AcademicPeriod, prev: AcademicPeriod | None) -> dict:
    dean = current_dean(faculty.id)
    unit = metrics.Unit(faculty.university_id, faculty_id=faculty.id)
    return {
        "id": str(faculty.id),
        "name": faculty.name,
        "code": faculty.code,
        "isActive": faculty.is_active,
        "programCount": sum(1 for p in faculty.programs if p.is_active),
        "dean": person(*dean) if dean else None,
        "metrics": metrics.compact(unit, period, prev),
    }


def list_faculties(principal: Principal, period: AcademicPeriod) -> list[dict]:
    stmt = select(Faculty).where(Faculty.university_id == principal.user.university_id).order_by(Faculty.name)
    if not principal.scope.whole_university:
        stmt = stmt.where(Faculty.id.in_(principal.scope.faculty_ids))
    prev = previous_period(period)
    return [faculty_summary(f, period, prev) for f in db.session.scalars(stmt)]


def create_faculty(university_id: uuid.UUID, name: str) -> Faculty:
    """The code is never typed by hand; it is derived from the name and kept unique."""
    name = name.strip()
    faculty = Faculty(university_id=university_id, name=name, code=unique_faculty_code(university_id, name))
    db.session.add(faculty)
    try:
        db.session.flush()
    except IntegrityError as err:
        db.session.rollback()
        raise ApiError("duplicate_faculty", "Ya existe una facultad con ese nombre o código.", 409) from err
    return faculty


def update_faculty(faculty: Faculty, *, name: str | None, code: str | None, is_active: bool | None) -> Faculty:
    if name is not None:
        faculty.name = name.strip()
    if code is not None:
        faculty.code = code.strip().upper()
    if is_active is not None:
        faculty.is_active = is_active
    try:
        db.session.flush()
    except IntegrityError as err:
        db.session.rollback()
        raise ApiError("duplicate_faculty", "Ya existe una facultad con ese nombre o código.", 409) from err
    return faculty


def assign_dean(faculty: Faculty, professor_id: uuid.UUID) -> dict:
    """Ends the current dean's term (if any) and appoints a professor of the university."""
    professor = db.session.get(Professor, professor_id)
    if not professor or professor.university_id != faculty.university_id or not professor.is_active:
        raise ApiError("invalid_professor", "Selecciona un profesor activo de la universidad.", 422)
    user = professor.profile.user
    if not user:
        raise ApiError("missing_account", "Ese profesor todavía no tiene cuenta institucional.", 409)

    today = date.today()
    for assignment in db.session.scalars(
        select(RoleAssignment).where(
            RoleAssignment.role == "decano", RoleAssignment.faculty_id == faculty.id, RoleAssignment.ends_on.is_(None)
        )
    ):
        if assignment.user_id == user.id:
            return person(professor.profile, user)
        assignment.ends_on = today
    db.session.flush()
    db.session.add(
        RoleAssignment(user_id=user.id, role="decano", university_id=faculty.university_id, faculty_id=faculty.id, starts_on=today)
    )
    db.session.flush()
    return person(professor.profile, user)


def dean_candidates(faculty: Faculty) -> list[dict]:
    """Active professors, this faculty's first."""
    rows = db.session.execute(
        select(Professor, Profile, User)
        .join(Profile, Profile.id == Professor.profile_id)
        .join(User, User.profile_id == Profile.id)
        .where(Professor.university_id == faculty.university_id, Professor.is_active)
        .order_by((Professor.faculty_id != faculty.id), Profile.first_surname, Profile.given_names)
    )
    return [
        {
            "professorId": str(prof.id),
            "name": profile.full_name,
            "email": user.email,
            "sameFaculty": prof.faculty_id == faculty.id,
            "academicDegree": prof.academic_degree,
        }
        for prof, profile, user in rows
    ]


def count_programs(faculty_id: uuid.UUID) -> int:
    return int(db.session.scalar(select(func.count()).select_from(Program).where(Program.faculty_id == faculty_id)) or 0)


def delete_faculty(faculty: Faculty) -> None:
    """Deletes a faculty, but only when nothing real hangs off it.

    Programs and professors point at a faculty with ON DELETE RESTRICT, so the
    database would already refuse this; checking first lets the rector see
    exactly what is in the way instead of a raw database error.
    """
    blockers = []
    programs = count_programs(faculty.id)
    if programs:
        blockers.append(f"{programs} programa(s)")
    professors = db.session.scalar(
        select(func.count()).select_from(Professor).where(Professor.faculty_id == faculty.id)
    )
    if professors:
        blockers.append(f"{professors} profesor(es)")
    if blockers:
        raise ApiError(
            "faculty_has_activity",
            "No puedes eliminar esta facultad porque tiene " + " y ".join(blockers) + ". Elimínalos o reasígnalos primero.",
            409,
        )

    db.session.delete(faculty)
    try:
        db.session.flush()
    except IntegrityError as err:
        db.session.rollback()
        raise ApiError(
            "faculty_has_activity", "No puedes eliminar esta facultad: todavía tiene información relacionada.", 409
        ) from err
