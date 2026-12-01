"""The student's report card: every enrolled subject with its published evaluations and final grade."""
from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import case, func, select

from ..auth.principal import Principal
from ..core.errors import Forbidden, NotFound
from ..extensions import db
from ..models import AcademicPeriod, Assessment, Attendance, CourseSection, Enrollment, Grade, Program, Student, University
from .common import professor_person


def _credit_weighted(rows: list[tuple[float, int]]) -> float | None:
    credits = sum(c for _, c in rows)
    return round(sum(g * c for g, c in rows) / credits, 2) if credits else None


def report(principal: Principal, period_id: uuid.UUID | None) -> dict:
    if not principal.scope.student_id:
        raise Forbidden("Este espacio es solo para estudiantes.")
    student = db.session.get(Student, principal.scope.student_id)
    passing = float(db.session.get(University, student.university_id).passing_grade)

    # Newest first, so the current period leads.
    periods = list(
        db.session.scalars(
            select(AcademicPeriod)
            .join(CourseSection, CourseSection.period_id == AcademicPeriod.id)
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .where(Enrollment.student_id == student.id, Enrollment.status == "inscrito")
            .distinct()
            .order_by(AcademicPeriod.starts_on.desc())
        )
    )
    if period_id and period_id not in {p.id for p in periods}:
        raise NotFound("No tienes matrícula en ese período.")

    query = (
        select(Enrollment, CourseSection, AcademicPeriod)
        .join(CourseSection, CourseSection.id == Enrollment.section_id)
        .join(AcademicPeriod, AcademicPeriod.id == CourseSection.period_id)
        .where(Enrollment.student_id == student.id, Enrollment.status == "inscrito")
        .order_by(AcademicPeriod.starts_on.desc())
    )
    rows = db.session.execute(query).all()
    finished = [(float(e.final_grade), s.subject.credits) for e, s, _ in rows if e.final_grade is not None]
    chosen = [r for r in rows if not period_id or r[2].id == period_id]
    chosen.sort(key=lambda r: (not r[2].is_current, -r[2].starts_on.toordinal(), r[1].subject.name))

    section_ids = {s.id for _, s, _ in chosen}
    enrollment_ids = [e.id for e, _, _ in chosen]
    # Only what the professor published; a published evaluation without a grade yet shows "-".
    assessments: dict[uuid.UUID, list[Assessment]] = defaultdict(list)
    if section_ids:
        for a in db.session.scalars(
            select(Assessment)
            .where(Assessment.section_id.in_(section_ids), Assessment.is_published.is_(True))
            .order_by(Assessment.due_on, Assessment.name)
        ):
            assessments[a.section_id].append(a)
    scores: dict[tuple[uuid.UUID, uuid.UUID], float] = {}
    absences: dict[uuid.UUID, int] = {}
    if enrollment_ids:
        scores = {
            (g.enrollment_id, g.assessment_id): float(g.score)
            for g in db.session.scalars(select(Grade).where(Grade.enrollment_id.in_(enrollment_ids)))
        }
        absences = dict(
            db.session.execute(
                select(Attendance.enrollment_id, func.sum(case((Attendance.status == "ausente", 1), else_=0)))
                .where(Attendance.enrollment_id.in_(enrollment_ids))
                .group_by(Attendance.enrollment_id)
            ).all()
        )

    subjects = []
    for enrollment, section, period in chosen:
        items = [
            {"id": str(a.id), "name": a.name, "weight": float(a.weight), "score": scores.get((enrollment.id, a.id))}
            for a in assessments[section.id]
        ]
        graded = [(i["score"], i["weight"]) for i in items if i["score"] is not None]
        final = float(enrollment.final_grade) if enrollment.final_grade is not None else None
        # Weighted sum of what is graded so far, as the paper report cards show it; the final grade wins once set.
        accumulated = final if final is not None else (round(sum(s * w for s, w in graded) / 100, 2) if graded else None)
        subjects.append(
            {
                "enrollmentId": str(enrollment.id),
                "sectionId": str(section.id),
                "subject": {"code": section.subject.code, "name": section.subject.name, "credits": section.subject.credits},
                "professor": professor_person(section.professor_id),
                "period": {"id": str(period.id), "code": period.code, "isCurrent": period.is_current},
                "status": "finalizada" if final is not None else "en_curso",
                "absences": int(absences.get(enrollment.id, 0) or 0),
                "assessments": items,
                "accumulated": accumulated,
                "finalGrade": final,
                "passed": enrollment.passed,
                # There is no per-subject remark in the data model.
                "observation": None,
            }
        )

    in_period = [(float(e.final_grade), s.subject.credits) for e, s, p in chosen if e.final_grade is not None]
    return {
        "programName": db.session.get(Program, student.program_id).name,
        "passingGrade": passing,
        "cumulativeAverage": _credit_weighted(finished),
        "periodAverage": _credit_weighted(in_period) if period_id else None,
        "periods": [{"id": str(p.id), "code": p.code, "isCurrent": p.is_current} for p in periods],
        "subjects": subjects,
    }
