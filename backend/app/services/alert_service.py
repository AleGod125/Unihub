"""Early academic warnings: explainable signals that prioritise follow-up.

Each alert lists the reasons that triggered it with the measured value and the
institution's threshold. Alerts never predict that a student will leave and
never trigger an academic decision on their own.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import ColumnElement, case, func, select

from ..extensions import db
from ..models import (
    AcademicPeriod,
    Activity,
    Assessment,
    Attendance,
    CourseSection,
    Enrollment,
    Grade,
    Profile,
    Program,
    Student,
    StudentPeriodRecord,
    Submission,
    University,
)
from .common import now
from .periods import previous_period



def _es(value: float, decimals: int) -> str:
    """Colombian decimal comma: 76,7 · 3,00."""
    return f"{float(value):.{decimals}f}".replace(".", ",")

def _students_in(period: AcademicPeriod, student_clause: ColumnElement[bool], section_clause: ColumnElement[bool] | None) -> list[uuid.UUID]:
    stmt = (
        select(Enrollment.student_id)
        .join(CourseSection, CourseSection.id == Enrollment.section_id)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Program, Program.id == Student.program_id)
        .where(CourseSection.period_id == period.id, Enrollment.status == "inscrito", student_clause)
        .distinct()
    )
    if section_clause is not None:
        stmt = stmt.where(section_clause)
    return list(db.session.scalars(stmt))


def signals(university: University, period: AcademicPeriod, student_ids: list[uuid.UUID],
            section_clause: ColumnElement[bool] | None = None) -> dict[uuid.UUID, list[dict]]:
    """Reasons per student. section_clause narrows to some groups (a professor's own)."""
    if not student_ids:
        return {}
    reasons: dict[uuid.UUID, list[dict]] = defaultdict(list)
    passing = Decimal(university.passing_grade)
    ids = student_ids

    base = select(Enrollment.id).join(CourseSection, CourseSection.id == Enrollment.section_id).where(
        CourseSection.period_id == period.id, Enrollment.status == "inscrito", Enrollment.student_id.in_(ids)
    )
    if section_clause is not None:
        base = base.where(section_clause)
    enrollment_ids = base.scalar_subquery()

    # Attendance across the student's groups this period.
    threshold = float(university.alert_attendance_below)
    for sid, total, attended in db.session.execute(
        select(
            Enrollment.student_id,
            func.count(Attendance.id),
            func.sum(case((Attendance.status.in_(("presente", "tarde", "justificada")), 1), else_=0)),
        )
        .join(Attendance, Attendance.enrollment_id == Enrollment.id)
        .where(Enrollment.id.in_(enrollment_ids))
        .group_by(Enrollment.student_id)
    ):
        if total >= 3:
            rate = round(100 * attended / total, 1)
            if rate < threshold:
                reasons[sid].append({"kind": "asistencia", "text": f"Asistencia de {_es(rate, 1)} % (umbral {threshold:.0f} %).", "value": rate})

    # Subjects currently below the passing grade.
    averages = (
        select(Enrollment.student_id, Enrollment.id.label("eid"),
               (func.sum(Grade.score * Assessment.weight) / func.nullif(func.sum(Assessment.weight), 0)).label("avg"))
        .join(Grade, Grade.enrollment_id == Enrollment.id)
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .where(Enrollment.id.in_(enrollment_ids))
        .group_by(Enrollment.student_id, Enrollment.id)
        .subquery()
    )
    failing_min = int(university.alert_failing_subjects)
    current_avg: dict[uuid.UUID, list[float]] = defaultdict(list)
    for sid, avg in db.session.execute(select(averages.c.student_id, averages.c.avg)):
        if avg is not None:
            current_avg[sid].append(float(avg))
    for sid, avgs in current_avg.items():
        failing = sum(1 for a in avgs if a < float(passing))
        if failing >= failing_min:
            reasons[sid].append({"kind": "rendimiento", "text": f"{failing} asignaturas por debajo de {_es(passing, 1)}.", "value": failing})

    # Published, overdue activities with nothing handed in.
    missing_min = int(university.alert_missing_submissions)
    overdue = (
        select(Enrollment.student_id, func.count())
        .join(Activity, Activity.section_id == Enrollment.section_id)
        .outerjoin(Submission, (Submission.activity_id == Activity.id) & (Submission.enrollment_id == Enrollment.id))
        .where(
            Enrollment.id.in_(enrollment_ids),
            Activity.status == "publicada",
            Activity.kind != "material",
            Activity.due_at < now(),
            Submission.id.is_(None),
        )
        .group_by(Enrollment.student_id)
    )
    for sid, missing in db.session.execute(overdue):
        if missing >= missing_min:
            reasons[sid].append({"kind": "entregas", "text": f"{missing} actividades vencidas sin entregar.", "value": int(missing)})

    # A sustained drop against the previous period's GPA.
    prev = previous_period(period)
    if prev:
        drop = float(university.alert_grade_drop)
        previous = dict(
            db.session.execute(
                select(StudentPeriodRecord.student_id, StudentPeriodRecord.period_gpa).where(
                    StudentPeriodRecord.period_id == prev.id, StudentPeriodRecord.student_id.in_(ids)
                )
            ).all()
        )
        for sid, avgs in current_avg.items():
            before = previous.get(sid)
            if before is None or not avgs:
                continue
            now_avg = sum(avgs) / len(avgs)
            if float(before) - now_avg >= drop:
                reasons[sid].append(
                    {"kind": "descenso", "text": f"Promedio de {_es(now_avg, 2)} frente a {_es(float(before), 2)} en {prev.code}.", "value": round(float(before) - now_avg, 2)}
                )
    return dict(reasons)


def alerts(university: University, period: AcademicPeriod, student_clause: ColumnElement[bool],
           section_clause: ColumnElement[bool] | None = None, limit: int = 100) -> dict:
    student_ids = _students_in(period, student_clause, section_clause)
    found = signals(university, period, student_ids, section_clause)
    if not found:
        return {"period": period.code, "total": 0, "items": [], "thresholds": thresholds(university)}
    ranked = sorted(found.items(), key=lambda kv: (-len(kv[1]), str(kv[0])))
    rows = {
        s.id: (s, p, prog)
        for s, p, prog in db.session.execute(
            select(Student, Profile, Program)
            .join(Profile, Profile.id == Student.profile_id)
            .join(Program, Program.id == Student.program_id)
            .where(Student.id.in_([sid for sid, _ in ranked[:limit]]))
        )
    }
    items = []
    for sid, reasons in ranked[:limit]:
        student, profile, program = rows[sid]
        items.append(
            {
                "studentId": str(sid),
                "name": profile.full_name,
                "code": student.student_code,
                "program": program.name,
                "level": student.current_level,
                "reasons": reasons,
            }
        )
    return {"period": period.code, "total": len(found), "items": items, "thresholds": thresholds(university)}


def thresholds(university: University) -> dict:
    return {
        "attendanceBelow": float(university.alert_attendance_below),
        "failingSubjects": int(university.alert_failing_subjects),
        "missingSubmissions": int(university.alert_missing_submissions),
        "gradeDrop": float(university.alert_grade_drop),
        "passingGrade": float(university.passing_grade),
    }
