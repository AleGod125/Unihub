"""Performance of deans (their faculty), directors (their program) and professors (their groups)."""
from __future__ import annotations

from sqlalchemy import case, distinct, func, select

from ..auth.principal import Principal
from ..extensions import db
from ..models import (
    AcademicPeriod,
    Assessment,
    Attendance,
    CourseSection,
    Enrollment,
    Faculty,
    Grade,
    Professor,
    Profile,
    Program,
    RoleAssignment,
    User,
)
from . import metrics_service as metrics
from .periods import previous_period


def _people_with_role(principal: Principal, role: str):
    stmt = (
        select(RoleAssignment, Profile, User)
        .join(User, User.id == RoleAssignment.user_id)
        .join(Profile, Profile.id == User.profile_id)
        .where(
            RoleAssignment.role == role,
            RoleAssignment.ends_on.is_(None),
            RoleAssignment.university_id == principal.user.university_id,
        )
    )
    return db.session.execute(stmt).all()


def deans(principal: Principal, period: AcademicPeriod) -> list[dict]:
    prev = previous_period(period)
    rows = []
    for assignment, profile, user in _people_with_role(principal, "decano"):
        faculty = db.session.get(Faculty, assignment.faculty_id)
        if not principal.scope.allows_faculty(faculty):
            continue
        unit = metrics.Unit(faculty.university_id, faculty_id=faculty.id)
        rows.append(
            {
                "name": profile.full_name,
                "email": user.email,
                "userId": str(user.id),
                "since": assignment.starts_on.isoformat(),
                "unit": {"type": "faculty", "id": str(faculty.id), "name": faculty.name},
                "metrics": metrics.compact(unit, period, prev),
            }
        )
    return sorted(rows, key=lambda r: r["unit"]["name"])


def directors(principal: Principal, period: AcademicPeriod) -> list[dict]:
    prev = previous_period(period)
    rows = []
    for assignment, profile, user in _people_with_role(principal, "director"):
        program = db.session.get(Program, assignment.program_id)
        if not principal.scope.allows_program(program):
            continue
        unit = metrics.Unit(program.faculty.university_id, program_id=program.id)
        rows.append(
            {
                "name": profile.full_name,
                "email": user.email,
                "userId": str(user.id),
                "since": assignment.starts_on.isoformat(),
                "unit": {"type": "program", "id": str(program.id), "name": program.name, "faculty": program.faculty.name},
                "metrics": metrics.compact(unit, period, prev),
            }
        )
    return sorted(rows, key=lambda r: (r["unit"]["faculty"], r["unit"]["name"]))


def professors(principal: Principal, period: AcademicPeriod) -> list[dict]:
    """One row per professor teaching in the period, within the caller's scope.

    The rector (whole university) also gets professors with no groups yet, such as a new hire.
    """
    graded = (
        select(
            CourseSection.professor_id.label("professor_id"),
            Enrollment.id.label("enrollment_id"),
            (func.sum(Grade.score * Assessment.weight) / func.sum(Assessment.weight)).label("grade"),
        )
        .join(CourseSection, CourseSection.id == Enrollment.section_id)
        .join(Grade, Grade.enrollment_id == Enrollment.id)
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .join(Program, Program.id == CourseSection.program_id)
        .where(CourseSection.period_id == period.id, Enrollment.status == "inscrito", principal.scope.program_filter())
        .group_by(CourseSection.professor_id, Enrollment.id)
        .subquery()
    )
    grades = {
        row.professor_id: row
        for row in db.session.execute(
            select(
                graded.c.professor_id,
                func.avg(graded.c.grade).label("avg"),
                func.avg(case((graded.c.grade >= metrics.PASSING_GRADE, 1.0), else_=0.0)).label("approval"),
                func.count(distinct(graded.c.enrollment_id)).label("enrollments"),
            ).group_by(graded.c.professor_id)
        )
    }
    load = {
        row.professor_id: row
        for row in db.session.execute(
            select(
                CourseSection.professor_id,
                func.count(distinct(CourseSection.id)).label("sections"),
                func.count(distinct(Enrollment.student_id)).label("students"),
            )
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .join(Program, Program.id == CourseSection.program_id)
            .where(CourseSection.period_id == period.id, principal.scope.program_filter())
            .group_by(CourseSection.professor_id)
        )
    }
    attendance = {
        row.professor_id: row.rate
        for row in db.session.execute(
            select(
                CourseSection.professor_id,
                func.avg(case((Attendance.status.in_(("presente", "tarde")), 1.0), else_=0.0)).label("rate"),
            )
            .join(CourseSection, CourseSection.id == Attendance.section_id)
            .join(Program, Program.id == CourseSection.program_id)
            .where(CourseSection.period_id == period.id, principal.scope.program_filter())
            .group_by(CourseSection.professor_id)
        )
    }
    listed = set(load)
    if principal.scope.whole_university:
        listed |= set(
            db.session.scalars(
                select(Professor.id).where(Professor.university_id == principal.user.university_id, Professor.is_active)
            )
        )
    people = db.session.execute(
        select(Professor, Profile, User, Faculty)
        .join(Profile, Profile.id == Professor.profile_id)
        .join(User, User.profile_id == Profile.id)
        .join(Faculty, Faculty.id == Professor.faculty_id)
        .where(Professor.id.in_(list(listed)))
    ).all()
    rows = []
    for prof, profile, user, faculty in people:
        g = grades.get(prof.id)
        rows.append(
            {
                "professorId": str(prof.id),
                "userId": str(user.id),
                "name": profile.full_name,
                "email": user.email,
                "faculty": faculty.name,
                "academicDegree": prof.academic_degree,
                "employment": prof.employment,
                "sections": load[prof.id].sections if prof.id in load else 0,
                "students": load[prof.id].students if prof.id in load else 0,
                "averageGrade": round(float(g.avg), 2) if g and g.avg is not None else None,
                "approvalRate": round(float(g.approval) * 100, 1) if g and g.approval is not None else None,
                "attendanceRate": round(float(attendance[prof.id]) * 100, 1) if attendance.get(prof.id) is not None else None,
            }
        )
    return sorted(rows, key=lambda r: (-(r["averageGrade"] or 0), r["name"]))
