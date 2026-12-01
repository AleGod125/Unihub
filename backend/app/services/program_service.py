"""Programs and their pénsum."""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    CourseSection,
    Enrollment,
    Faculty,
    Professor,
    Profile,
    Program,
    ProgramCurriculum,
    RoleAssignment,
    Student,
    Subject,
    User,
)
from . import metrics_service as metrics
from .codes import unique_program_code
from .common import meeting_dict, professor_person, section_meetings
from .periods import previous_period
from .serializers import person


def get_program(principal: Principal, program_id: uuid.UUID) -> Program:
    program = db.session.get(Program, program_id)
    if not program or program.faculty.university_id != principal.user.university_id:
        raise NotFound("No existe ese programa.")
    if not principal.scope.allows_program(program):
        raise Forbidden()
    return program


def current_director(program_id: uuid.UUID) -> tuple[Profile, User] | None:
    row = db.session.execute(
        select(Profile, User)
        .join(User, User.profile_id == Profile.id)
        .join(RoleAssignment, RoleAssignment.user_id == User.id)
        .where(RoleAssignment.role == "director", RoleAssignment.program_id == program_id, RoleAssignment.ends_on.is_(None))
    ).first()
    return (row[0], row[1]) if row else None


def assign_director(program: Program, professor_id: uuid.UUID) -> dict:
    """Ends the current director's term (if any) and appoints a professor of the university."""
    professor = db.session.get(Professor, professor_id)
    university_id = program.faculty.university_id
    if not professor or professor.university_id != university_id or not professor.is_active:
        raise ApiError("invalid_professor", "Selecciona un profesor activo de la universidad.", 422)
    user = professor.profile.user
    if not user:
        raise ApiError("missing_account", "Ese profesor todavía no tiene cuenta institucional.", 409)

    today = date.today()
    for assignment in db.session.scalars(
        select(RoleAssignment).where(
            RoleAssignment.role == "director", RoleAssignment.program_id == program.id, RoleAssignment.ends_on.is_(None)
        )
    ):
        if assignment.user_id == user.id:
            return person(professor.profile, user)
        assignment.ends_on = today
    db.session.flush()
    db.session.add(
        RoleAssignment(user_id=user.id, role="director", university_id=university_id, program_id=program.id, starts_on=today)
    )
    db.session.flush()
    return person(professor.profile, user)


def director_candidates(program: Program) -> list[dict]:
    """Active professors, this program's faculty first."""
    faculty_id = program.faculty_id
    rows = db.session.execute(
        select(Professor, Profile, User)
        .join(Profile, Profile.id == Professor.profile_id)
        .join(User, User.profile_id == Profile.id)
        .where(Professor.university_id == program.faculty.university_id, Professor.is_active)
        .order_by((Professor.faculty_id != faculty_id), Profile.first_surname, Profile.given_names)
    )
    return [
        {
            "professorId": str(prof.id),
            "name": profile.full_name,
            "email": user.email,
            "sameFaculty": prof.faculty_id == faculty_id,
            "academicDegree": prof.academic_degree,
        }
        for prof, profile, user in rows
    ]


def program_summary(program: Program, period: AcademicPeriod, prev: AcademicPeriod | None) -> dict:
    director = current_director(program.id)
    unit = metrics.Unit(program.faculty.university_id, program_id=program.id)
    return {
        "id": str(program.id),
        "name": program.name,
        "code": program.code,
        "level": program.level,
        "modality": program.modality,
        "shift": program.shift,
        "durationSemesters": program.duration_semesters,
        "isActive": program.is_active,
        "faculty": {"id": str(program.faculty_id), "name": program.faculty.name},
        "director": person(*director) if director else None,
        "metrics": metrics.compact(unit, period, prev),
    }


def list_programs(principal: Principal, period: AcademicPeriod, faculty_id: uuid.UUID | None = None) -> list[dict]:
    stmt = (
        select(Program)
        .join(Faculty, Faculty.id == Program.faculty_id)
        .where(Faculty.university_id == principal.user.university_id, principal.scope.program_filter())
        .order_by(Faculty.name, Program.name)
    )
    if faculty_id:
        stmt = stmt.where(Program.faculty_id == faculty_id)
    prev = previous_period(period)
    return [program_summary(p, period, prev) for p in db.session.scalars(stmt)]


def curriculum(program: Program) -> dict:
    rows = db.session.execute(
        select(ProgramCurriculum, Subject)
        .join(Subject, Subject.id == ProgramCurriculum.subject_id)
        .where(ProgramCurriculum.program_id == program.id)
        .order_by(ProgramCurriculum.semester_level, Subject.name)
    ).all()
    levels: dict[int, list[dict]] = {}
    for entry, subject in rows:
        levels.setdefault(entry.semester_level, []).append(
            {
                "id": str(entry.id),
                "subjectId": str(subject.id),
                "code": subject.code,
                "name": subject.name,
                "credits": subject.credits,
                "isRequired": entry.is_required,
            }
        )
    return {
        "programId": str(program.id),
        "durationSemesters": program.duration_semesters,
        "totalCredits": sum(s["credits"] for subjects in levels.values() for s in subjects),
        "totalSubjects": sum(len(s) for s in levels.values()),
        "levels": [{"level": lvl, "subjects": levels.get(lvl, [])} for lvl in range(1, program.duration_semesters + 1)],
    }


def subject_overview(program: Program, subject_id: uuid.UUID, period: AcademicPeriod) -> dict:
    """What a pénsum card expands into: who teaches this subject this period, when, and how many
    students are in each group — for anyone who can already see this program's pénsum."""
    entry = db.session.execute(
        select(ProgramCurriculum, Subject)
        .join(Subject, Subject.id == ProgramCurriculum.subject_id)
        .where(ProgramCurriculum.program_id == program.id, ProgramCurriculum.subject_id == subject_id)
    ).first()
    if not entry:
        raise NotFound("Esa asignatura no está en el pénsum de este programa.")
    curriculum_entry, subject = entry
    sections = list(
        db.session.scalars(
            select(CourseSection)
            .where(CourseSection.subject_id == subject_id, CourseSection.program_id == program.id, CourseSection.period_id == period.id)
            .order_by(CourseSection.group_code)
        )
    )
    section_ids = [s.id for s in sections]
    enrolled = dict(
        db.session.execute(
            select(Enrollment.section_id, func.count())
            .where(Enrollment.section_id.in_(section_ids), Enrollment.status == "inscrito")
            .group_by(Enrollment.section_id)
        ).all()
    )
    meetings = section_meetings(section_ids)
    return {
        "subject": {
            "id": str(subject.id),
            "code": subject.code,
            "name": subject.name,
            "credits": subject.credits,
            "isRequired": curriculum_entry.is_required,
            "semesterLevel": curriculum_entry.semester_level,
        },
        "period": period.code,
        "groups": [
            {
                "id": str(s.id),
                "groupCode": s.group_code,
                "status": s.status,
                "modality": s.modality,
                "professor": professor_person(s.professor_id),
                "meetings": [meeting_dict(m) for m in meetings.get(s.id, [])],
                "enrolled": enrolled.get(s.id, 0),
                "capacity": s.capacity,
            }
            for s in sections
        ],
    }


def _next_subject_code(university_id: uuid.UUID, program: Program) -> str:
    """First free code of the form <PROGRAM>-N001, never colliding with existing codes."""
    prefix = f"{program.code[:4].upper()}-N"
    taken = set(
        db.session.scalars(select(Subject.code).where(Subject.university_id == university_id, Subject.code.like(f"{prefix}%")))
    )
    number = 1
    while f"{prefix}{number:03d}" in taken:
        number += 1
    return f"{prefix}{number:03d}"


def add_to_curriculum(program: Program, *, level: int, name: str | None, credits: int | None,
                      subject_id: uuid.UUID | None, is_required: bool) -> None:
    if level < 1 or level > program.duration_semesters:
        raise ApiError("invalid_level", f"El semestre debe estar entre 1 y {program.duration_semesters}.", 422)
    university_id = program.faculty.university_id
    if subject_id:
        subject = db.session.get(Subject, subject_id)
        if not subject or subject.university_id != university_id:
            raise NotFound("No existe esa asignatura.")
    else:
        if not name or not credits:
            raise ApiError("invalid_subject", "Indica el nombre y los créditos de la asignatura.", 422)
        subject = Subject(
            university_id=university_id,
            faculty_id=program.faculty_id,
            code=_next_subject_code(university_id, program),
            name=name.strip(),
            credits=credits,
        )
        db.session.add(subject)
        db.session.flush()
    db.session.add(ProgramCurriculum(program_id=program.id, subject_id=subject.id, semester_level=level, is_required=is_required))
    try:
        db.session.flush()
    except IntegrityError as err:
        db.session.rollback()
        raise ApiError("duplicate_subject", "Esa asignatura ya está en el pénsum del programa.", 409) from err


def remove_from_curriculum(program: Program, entry_id: uuid.UUID) -> None:
    entry = db.session.get(ProgramCurriculum, entry_id)
    if not entry or entry.program_id != program.id:
        raise NotFound("Esa asignatura no está en el pénsum.")
    db.session.delete(entry)
    db.session.flush()


def create_program(faculty: Faculty, *, name: str, level: str, modality: str, shift: str, duration_semesters: int) -> Program:
    """The code is never typed by hand; it is derived from the name and kept unique within the faculty."""
    name = name.strip()
    program = Program(
        faculty_id=faculty.id,
        name=name,
        code=unique_program_code(faculty.id, name),
        level=level,
        modality=modality,
        shift=shift,
        duration_semesters=duration_semesters,
    )
    db.session.add(program)
    try:
        db.session.flush()
    except IntegrityError as err:
        db.session.rollback()
        raise ApiError(
            "duplicate_program", "Ya existe un programa con ese nombre y esa jornada en esta facultad.", 409
        ) from err
    return program


def delete_program(program: Program) -> None:
    """Deletes a program, but only when it has no real academic activity.

    Students and course sections point at a program with ON DELETE RESTRICT;
    checking first lets the rector see exactly what is in the way. The pénsum
    itself (program_curriculum) cascades away with the program.
    """
    blockers = []
    students = db.session.scalar(select(func.count()).select_from(Student).where(Student.program_id == program.id))
    if students:
        blockers.append(f"{students} estudiante(s) matriculados")
    sections = db.session.scalar(
        select(func.count()).select_from(CourseSection).where(CourseSection.program_id == program.id)
    )
    if sections:
        blockers.append(f"{sections} grupo(s) académicos")
    if blockers:
        raise ApiError(
            "program_has_activity",
            "No puedes eliminar este programa porque tiene " + " y ".join(blockers) + ". Desactívalo en su lugar.",
            409,
        )

    db.session.delete(program)
    try:
        db.session.flush()
    except IntegrityError as err:
        db.session.rollback()
        raise ApiError(
            "program_has_activity", "No puedes eliminar este programa: todavía tiene información relacionada.", 409
        ) from err
