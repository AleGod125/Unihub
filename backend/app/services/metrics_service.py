"""Institutional metrics for a unit (university, faculty or program) and period.

Definitions (also in docs/infraestructura/metricas.md):
- Estudiantes: students enrolled in the period (status 'activo', or 'graduado'
  for those who finished the program at the end of it).
- Crecimiento: % change of active students against the previous period.
- Deserción: of the students who were 'activo' in the previous period (so not
  graduating), the share with no 'activo'/'graduado'/'aplazado' record in this
  period.  Retención = 1 - deserción.
- Rendimiento: average of each enrollment's weighted grade (graded assessments
  so far), scale 0–5. Works for closed and in-progress periods alike.
- Aprobación: share of enrollments whose weighted grade is >= 3.0.
- Asistencia: share of attendance marks that are 'presente' or 'tarde'.
Rates are compared in percentage points; counts in percent.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, case, distinct, func, select

from ..extensions import db
from ..models import (
    AcademicPeriod,
    Assessment,
    Attendance,
    CourseSection,
    Enrollment,
    Faculty,
    Grade,
    Program,
    StudentPeriodRecord,
)
from .periods import periods_until, previous_period

PASSING_GRADE = 3.0


@dataclass(frozen=True)
class Unit:
    """Which slice of the university a metric covers."""

    university_id: uuid.UUID
    faculty_id: uuid.UUID | None = None
    program_id: uuid.UUID | None = None

    def program_clause(self, program_col):
        """Restrict a program_id column to this unit (via faculties when needed)."""
        if self.program_id:
            return program_col == self.program_id
        programs = select(Program.id).join(Faculty, Faculty.id == Program.faculty_id).where(
            Faculty.university_id == self.university_id
        )
        if self.faculty_id:
            programs = programs.where(Program.faculty_id == self.faculty_id)
        return program_col.in_(programs)


def _scalar(stmt: Select) -> float | None:
    value = db.session.scalar(stmt)
    return float(value) if value is not None else None


ENROLLED_STATUSES = ("activo", "graduado")


def active_students(unit: Unit, period: AcademicPeriod) -> int:
    return int(
        db.session.scalar(
            select(func.count())
            .select_from(StudentPeriodRecord)
            .where(
                StudentPeriodRecord.period_id == period.id,
                StudentPeriodRecord.status.in_(ENROLLED_STATUSES),
                unit.program_clause(StudentPeriodRecord.program_id),
            )
        )
        or 0
    )


def _count_status(unit: Unit, period: AcademicPeriod, *, status: str | None = None, new: bool = False) -> int:
    stmt = select(func.count()).select_from(StudentPeriodRecord).where(
        StudentPeriodRecord.period_id == period.id, unit.program_clause(StudentPeriodRecord.program_id)
    )
    if status:
        stmt = stmt.where(StudentPeriodRecord.status == status)
    if new:
        stmt = stmt.where(StudentPeriodRecord.is_new.is_(True))
    return int(db.session.scalar(stmt) or 0)


def desertion_rate(unit: Unit, period: AcademicPeriod) -> float | None:
    prev = previous_period(period)
    if not prev:
        return None
    base = (
        select(StudentPeriodRecord.student_id)
        .where(
            StudentPeriodRecord.period_id == prev.id,
            StudentPeriodRecord.status == "activo",
            unit.program_clause(StudentPeriodRecord.program_id),
        )
        .subquery()
    )
    continued = select(StudentPeriodRecord.student_id).where(
        StudentPeriodRecord.period_id == period.id,
        StudentPeriodRecord.status.in_(("activo", "graduado", "aplazado")),
    )
    total = db.session.scalar(select(func.count()).select_from(base)) or 0
    if not total:
        return None
    left = db.session.scalar(select(func.count()).select_from(base).where(base.c.student_id.not_in(continued))) or 0
    return left / total


def _enrollment_grades(unit: Unit, period: AcademicPeriod, extra=None):
    """Subquery: one row per enrollment with its weighted grade so far."""
    stmt = (
        select(
            Enrollment.id.label("enrollment_id"),
            (func.sum(Grade.score * Assessment.weight) / func.sum(Assessment.weight)).label("grade"),
        )
        .join(CourseSection, CourseSection.id == Enrollment.section_id)
        .join(Grade, Grade.enrollment_id == Enrollment.id)
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .where(
            CourseSection.period_id == period.id,
            Enrollment.status == "inscrito",
            unit.program_clause(CourseSection.program_id),
        )
        .group_by(Enrollment.id)
    )
    if extra is not None:
        stmt = stmt.where(extra)
    return stmt.subquery()


def grade_stats(unit: Unit, period: AcademicPeriod, extra=None) -> tuple[float | None, float | None]:
    graded = _enrollment_grades(unit, period, extra)
    row = db.session.execute(
        select(
            func.avg(graded.c.grade),
            func.avg(case((graded.c.grade >= PASSING_GRADE, 1.0), else_=0.0)),
        )
    ).one()
    return (float(row[0]) if row[0] is not None else None, float(row[1]) if row[1] is not None else None)


def attendance_rate(unit: Unit, period: AcademicPeriod, extra=None) -> float | None:
    stmt = (
        select(func.avg(case((Attendance.status.in_(("presente", "tarde")), 1.0), else_=0.0)))
        .join(CourseSection, CourseSection.id == Attendance.section_id)
        .where(CourseSection.period_id == period.id, unit.program_clause(CourseSection.program_id))
    )
    if extra is not None:
        stmt = stmt.where(extra)
    return _scalar(stmt)


def professor_count(unit: Unit, period: AcademicPeriod) -> int:
    return int(
        db.session.scalar(
            select(func.count(distinct(CourseSection.professor_id))).where(
                CourseSection.period_id == period.id,
                CourseSection.professor_id.is_not(None),
                unit.program_clause(CourseSection.program_id),
            )
        )
        or 0
    )


def _structure_counts(unit: Unit) -> tuple[int, int]:
    faculties = select(func.count()).select_from(Faculty).where(Faculty.university_id == unit.university_id, Faculty.is_active)
    programs = (
        select(func.count())
        .select_from(Program)
        .join(Faculty, Faculty.id == Program.faculty_id)
        .where(Faculty.university_id == unit.university_id, Program.is_active)
    )
    if unit.faculty_id:
        faculties = faculties.where(Faculty.id == unit.faculty_id)
        programs = programs.where(Program.faculty_id == unit.faculty_id)
    if unit.program_id:
        programs = programs.where(Program.id == unit.program_id)
    return int(db.session.scalar(faculties) or 0), int(db.session.scalar(programs) or 0)


# --- Comparison helpers ---------------------------------------------------------


def compare_count(current: float | None, previous: float | None) -> dict:
    change = None
    if current is not None and previous:
        change = round((current - previous) / previous * 100, 1)
    return {"value": current, "previous": previous, "change": change, "changeKind": "percent"}


def compare_rate(current: float | None, previous: float | None, digits: int = 1) -> dict:
    """Rates as percentages, change in percentage points."""
    to_pct = lambda v: round(v * 100, digits) if v is not None else None  # noqa: E731
    cur, prev = to_pct(current), to_pct(previous)
    change = round(cur - prev, digits) if cur is not None and prev is not None else None
    return {"value": cur, "previous": prev, "change": change, "changeKind": "points"}


def compare_grade(current: float | None, previous: float | None) -> dict:
    cur = round(current, 2) if current is not None else None
    prev = round(previous, 2) if previous is not None else None
    change = round(cur - prev, 2) if cur is not None and prev is not None else None
    return {"value": cur, "previous": prev, "change": change, "changeKind": "absolute"}


# --- Public API -----------------------------------------------------------------


def snapshot(unit: Unit, period: AcademicPeriod) -> dict:
    """Raw metrics for one period (no comparison)."""
    avg, approval = grade_stats(unit, period)
    return {
        "students": active_students(unit, period),
        "newStudents": _count_status(unit, period, new=True),
        "graduates": _count_status(unit, period, status="graduado"),
        "professors": professor_count(unit, period),
        "averageGrade": avg,
        "approvalRate": approval,
        "attendanceRate": attendance_rate(unit, period),
        "desertionRate": desertion_rate(unit, period),
    }


def overview(unit: Unit, period: AcademicPeriod) -> dict:
    prev = previous_period(period)
    now = snapshot(unit, period)
    before = snapshot(unit, prev) if prev else {k: None for k in now}
    faculties, programs = _structure_counts(unit)
    desertion_now, desertion_before = now["desertionRate"], before["desertionRate"]
    return {
        "period": period.code,
        "previousPeriod": prev.code if prev else None,
        "isCurrentPeriod": period.is_current,
        "facultyCount": faculties,
        "programCount": programs,
        "students": compare_count(now["students"], before["students"]),
        "newStudents": compare_count(now["newStudents"], before["newStudents"]),
        "graduates": compare_count(now["graduates"], before["graduates"]),
        "professors": compare_count(now["professors"], before["professors"]),
        "averageGrade": compare_grade(now["averageGrade"], before["averageGrade"]),
        "approvalRate": compare_rate(now["approvalRate"], before["approvalRate"]),
        "attendanceRate": compare_rate(now["attendanceRate"], before["attendanceRate"]),
        "desertionRate": compare_rate(desertion_now, desertion_before),
        "retentionRate": compare_rate(
            1 - desertion_now if desertion_now is not None else None,
            1 - desertion_before if desertion_before is not None else None,
        ),
    }


def evolution(unit: Unit, period: AcademicPeriod, limit: int = 6) -> list[dict]:
    series = []
    for p in periods_until(period, limit):
        s = snapshot(unit, p)
        series.append(
            {
                "period": p.code,
                "students": s["students"],
                "averageGrade": round(s["averageGrade"], 2) if s["averageGrade"] is not None else None,
                "approvalRate": round(s["approvalRate"] * 100, 1) if s["approvalRate"] is not None else None,
                "desertionRate": round(s["desertionRate"] * 100, 1) if s["desertionRate"] is not None else None,
                "attendanceRate": round(s["attendanceRate"] * 100, 1) if s["attendanceRate"] is not None else None,
            }
        )
    return series


def compact(unit: Unit, period: AcademicPeriod, prev: AcademicPeriod | None) -> dict:
    """Short comparison used in faculty/program tables."""
    students_now = active_students(unit, period)
    students_before = active_students(unit, prev) if prev else None
    avg, approval = grade_stats(unit, period)
    return {
        "students": compare_count(students_now, students_before),
        "averageGrade": round(avg, 2) if avg is not None else None,
        "approvalRate": round(approval * 100, 1) if approval is not None else None,
        "attendanceRate": (lambda r: round(r * 100, 1) if r is not None else None)(attendance_rate(unit, period)),
        "desertionRate": (lambda r: round(r * 100, 1) if r is not None else None)(desertion_rate(unit, period)),
    }
