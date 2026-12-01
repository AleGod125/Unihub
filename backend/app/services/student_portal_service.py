"""The student's own space: current timetable and courses, per-course space, grades, history and progress.

Everything here is filtered to the signed-in student's own enrolments; the
active space shows the current period, history keeps every previous one.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import case, func, select

from ..auth.principal import Principal
from ..core.errors import Forbidden, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    Activity,
    Assessment,
    Attendance,
    CourseSection,
    Enrollment,
    Grade,
    Meeting,
    Program,
    ProgramCurriculum,
    Student,
    StudentPeriodRecord,
    Subject,
    Submission,
    University,
)
from . import alert_service, coursework_service, enrollment_service, rating_service
from .common import WEEKDAYS, get_section, meeting_dict, now, professor_person, section_meetings, upcoming_classes


def _student(principal: Principal) -> Student:
    if not principal.scope.student_id:
        raise Forbidden("Este espacio es solo para estudiantes.")
    return db.session.get(Student, principal.scope.student_id)


def _current_period(university_id: uuid.UUID) -> AcademicPeriod | None:
    return db.session.scalar(
        select(AcademicPeriod).where(AcademicPeriod.university_id == university_id, AcademicPeriod.is_current.is_(True))
    )


def _my_sections(student_id: uuid.UUID, period_id: uuid.UUID) -> list[tuple[CourseSection, Enrollment]]:
    return list(
        db.session.execute(
            select(CourseSection, Enrollment)
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .where(Enrollment.student_id == student_id, Enrollment.status == "inscrito", CourseSection.period_id == period_id)
        ).all()
    )


def _published_average(enrollment_ids: list[uuid.UUID]) -> dict[uuid.UUID, float | None]:
    if not enrollment_ids:
        return {}
    rows = db.session.execute(
        select(Grade.enrollment_id, func.sum(Grade.score * Assessment.weight) / func.nullif(func.sum(Assessment.weight), 0))
        .join(Assessment, Assessment.id == Grade.assessment_id)
        .where(Grade.enrollment_id.in_(enrollment_ids), Assessment.is_published.is_(True))
        .group_by(Grade.enrollment_id)
    )
    return {eid: round(float(avg), 2) if avg is not None else None for eid, avg in rows}


def _attendance(enrollment_ids: list[uuid.UUID]) -> dict[uuid.UUID, float | None]:
    if not enrollment_ids:
        return {}
    rows = db.session.execute(
        select(Attendance.enrollment_id, func.count(),
               func.sum(case((Attendance.status.in_(("presente", "tarde", "justificada")), 1), else_=0)))
        .where(Attendance.enrollment_id.in_(enrollment_ids))
        .group_by(Attendance.enrollment_id)
    )
    return {eid: round(100 * a / n, 1) if n else None for eid, n, a in rows}


def schedule(principal: Principal, period_id: uuid.UUID | None) -> dict:
    """The student's weekly timetable for the current period, or for the period being enrolled once they confirmed it."""
    student = _student(principal)
    current = _current_period(student.university_id)
    opening = enrollment_service.open_period(student.university_id)
    options = [p for p in (current, opening if opening and (not current or opening.id != current.id) else None) if p]
    periods = []
    for p in options:
        taken = _my_sections(student.id, p.id)
        periods.append({"id": str(p.id), "code": p.code, "isCurrent": bool(current and p.id == current.id),
                        "enrollmentOpen": bool(opening and p.id == opening.id), "enrolled": bool(taken)})
    chosen = next((p for p in options if p.id == period_id), None) if period_id else None
    chosen = chosen or current or opening
    timetable: list[dict] = []
    courses: list[dict] = []
    if chosen:
        pairs = _my_sections(student.id, chosen.id)
        meetings = section_meetings(s.id for s, _ in pairs)
        for s, _ in pairs:
            courses.append({"sectionId": str(s.id), "subject": s.subject.name, "code": s.subject.code, "credits": s.subject.credits,
                            "groupCode": s.group_code, "professor": professor_person(s.professor_id),
                            "meetings": [meeting_dict(m) for m in meetings[s.id]]})
            for m in meetings[s.id]:
                timetable.append({**meeting_dict(m), "subject": s.subject.name, "sectionId": str(s.id), "groupCode": s.group_code})
    return {"periods": periods, "selectedId": str(chosen.id) if chosen else None, "timetable": timetable, "courses": courses,
            "credits": sum(c["credits"] for c in courses)}


def dashboard(principal: Principal) -> dict:
    student = _student(principal)
    program = db.session.get(Program, student.program_id)
    university = db.session.get(University, student.university_id)
    period = _current_period(student.university_id)
    courses: list[dict] = []
    timetable: list[dict] = []
    next_classes: list[dict] = []
    pending: list[dict] = []
    upcoming_meetings: list[dict] = []
    recent_grades: list[dict] = []
    semester_avg = attendance_rate = None
    alerts: list[dict] = []
    if period:
        pairs = _my_sections(student.id, period.id)
        sections = [s for s, _ in pairs]
        meetings = section_meetings(s.id for s in sections)
        eids = [e.id for _, e in pairs]
        averages = _published_average(eids)
        attendance = _attendance(eids)
        for s, e in pairs:
            courses.append(
                {"sectionId": str(s.id), "subject": s.subject.name, "code": s.subject.code, "credits": s.subject.credits,
                 "groupCode": s.group_code, "professor": professor_person(s.professor_id),
                 "average": averages.get(e.id), "attendanceRate": attendance.get(e.id)}
            )
            for m in meetings[s.id]:
                timetable.append({**meeting_dict(m), "subject": s.subject.name, "sectionId": str(s.id), "groupCode": s.group_code})
        next_classes = upcoming_classes(sections, meetings)
        graded = [(averages[e.id], s.subject.credits) for s, e in pairs if averages.get(e.id) is not None]
        semester_avg = round(sum(a * c for a, c in graded) / sum(c for _, c in graded), 2) if graded else None
        rates = [r for r in attendance.values() if r is not None]
        attendance_rate = round(sum(rates) / len(rates), 1) if rates else None
        section_ids = [s.id for s in sections]
        if section_ids:
            enrollment_by_section = {s.id: e.id for s, e in pairs}
            submitted = set(db.session.scalars(select(Submission.activity_id).where(Submission.enrollment_id.in_(eids))))
            for a in db.session.scalars(
                select(Activity).where(
                    Activity.section_id.in_(section_ids), Activity.status == "publicada", Activity.kind != "material",
                    Activity.due_at.is_not(None), (Activity.publish_at.is_(None)) | (Activity.publish_at <= now()),
                ).order_by(Activity.due_at).limit(50)  # overdue ones included: a missed hand-in is still pending
            ):
                if a.id not in submitted:
                    section = next(s for s in sections if s.id == a.section_id)
                    pending.append({"id": str(a.id), "title": a.title, "kind": a.kind, "dueAt": a.due_at.isoformat(),
                                    "subject": section.subject.name, "sectionId": str(section.id)})
            for m in db.session.scalars(
                select(Meeting).where(
                    Meeting.section_id.in_(section_ids), Meeting.status == "programada",
                    # still listed while it is on (a live class started minutes ago)
                    Meeting.starts_at + func.make_interval(0, 0, 0, 0, 0, Meeting.duration_minutes) >= now(),
                )
                .order_by(Meeting.starts_at).limit(5)
            ):
                section = next(s for s in sections if s.id == m.section_id)
                upcoming_meetings.append({"id": str(m.id), "title": m.title, "startsAt": m.starts_at.isoformat(), "mode": m.mode,
                                          "joinUrl": m.join_url, "location": m.location, "subject": section.subject.name,
                                          "sectionId": str(section.id)})
            for assessment, grade, section in db.session.execute(
                select(Assessment, Grade, CourseSection)
                .join(Grade, Grade.assessment_id == Assessment.id)
                .join(CourseSection, CourseSection.id == Assessment.section_id)
                .where(Grade.enrollment_id.in_(eids), Assessment.is_published.is_(True))
                .order_by(Grade.updated_at.desc())
                .limit(6)
            ):
                recent_grades.append({"assessment": assessment.name, "score": float(grade.score), "weight": float(assessment.weight),
                                      "subject": section.subject.name, "sectionId": str(section.id)})
            del enrollment_by_section
        alerts = alert_service.signals(university, period, [student.id]).get(student.id, [])
    enrollment_period = enrollment_service.open_period(student.university_id)
    return {
        "student": {"code": student.student_code, "level": student.current_level, "status": student.status},
        "program": {"id": str(program.id), "name": program.name},
        "period": {"code": period.code, "endsOn": period.ends_on.isoformat()} if period else None,
        "courses": courses,
        "timetable": timetable,
        "nextClasses": next_classes,
        "pendingActivities": pending,
        "upcomingMeetings": upcoming_meetings,
        "recentGrades": recent_grades,
        "semesterAverage": semester_avg,
        "attendanceRate": attendance_rate,
        "alerts": alerts,
        "progress": _progress_summary(student),
        "enrollmentOpen": {"code": enrollment_period.code} if enrollment_period else None,
        "pendingRatings": len(rating_service.pending(principal)),
        "passingGrade": float(university.passing_grade),
    }


def course_space(principal: Principal, section_id: uuid.UUID) -> dict:
    student = _student(principal)
    section, program = get_section(principal, section_id, "view")
    enrollment = principal.scope.enrolled_in(section)
    if not enrollment:
        raise NotFound("No estás inscrito en ese grupo.")
    period = db.session.get(AcademicPeriod, section.period_id)
    grades = db.session.execute(
        select(Assessment, Grade)
        .outerjoin(Grade, (Grade.assessment_id == Assessment.id) & (Grade.enrollment_id == enrollment.id))
        .where(Assessment.section_id == section.id, Assessment.is_published.is_(True))
        .order_by(Assessment.due_on, Assessment.name)
    ).all()
    attendance = list(
        db.session.scalars(select(Attendance).where(Attendance.enrollment_id == enrollment.id).order_by(Attendance.session_date.desc()))
    )
    attended = sum(1 for a in attendance if a.status in ("presente", "tarde", "justificada"))
    meetings_rows = db.session.scalars(
        select(Meeting).where(Meeting.section_id == section.id).order_by(Meeting.starts_at.desc()).limit(20)
    )
    avg = _published_average([enrollment.id]).get(enrollment.id)
    return {
        "section": {
            "id": str(section.id), "groupCode": section.group_code, "modality": section.modality,
            "subject": {"code": section.subject.code, "name": section.subject.name, "credits": section.subject.credits},
            "program": program.name, "period": period.code, "isCurrent": period.is_current,
            "professor": professor_person(section.professor_id),
            "meetings": [meeting_dict(m) for m in section.meetings],
        },
        "grades": [
            {"id": str(a.id), "name": a.name, "description": a.description, "weight": float(a.weight),
             "dueOn": a.due_on.isoformat() if a.due_on else None, "score": float(g.score) if g else None}
            for a, g in grades
        ],
        "average": avg,
        "finalGrade": float(enrollment.final_grade) if enrollment.final_grade is not None else None,
        "passed": enrollment.passed,
        "attendance": {
            "rate": round(100 * attended / len(attendance), 1) if attendance else None,
            "absences": sum(1 for a in attendance if a.status == "ausente"),
            "sessions": [{"date": a.session_date.isoformat(), "status": a.status} for a in attendance],
        },
        "activities": coursework_service.list_activities(principal, section.id),
        "meetings": [
            {"id": str(m.id), "title": m.title, "description": m.description, "startsAt": m.starts_at.isoformat(),
             "durationMinutes": m.duration_minutes, "mode": m.mode, "location": m.location,
             "joinUrl": m.join_url if m.status == "programada" else None, "status": m.status}
            for m in meetings_rows
        ],
        "passingGrade": float(db.session.get(University, student.university_id).passing_grade),
    }


def history(principal: Principal) -> list[dict]:
    student = _student(principal)
    records = {
        r.period_id: r
        for r in db.session.scalars(select(StudentPeriodRecord).where(StudentPeriodRecord.student_id == student.id))
    }
    rows = db.session.execute(
        select(AcademicPeriod, CourseSection, Enrollment)
        .join(CourseSection, CourseSection.period_id == AcademicPeriod.id)
        .join(Enrollment, Enrollment.section_id == CourseSection.id)
        .where(Enrollment.student_id == student.id, Enrollment.status == "inscrito")
        .order_by(AcademicPeriod.starts_on.desc())
    ).all()
    by_period: dict[uuid.UUID, dict] = {}
    for period, section, enrollment in rows:
        record = records.get(period.id)
        entry = by_period.setdefault(
            period.id,
            {"period": period.code, "isCurrent": period.is_current, "level": record.semester_level if record else None,
             "status": record.status if record else None,
             "gpa": float(record.period_gpa) if record and record.period_gpa is not None else None,
             "creditsAttempted": record.credits_attempted if record else None,
             "creditsPassed": record.credits_passed if record else None, "subjects": []},
        )
        entry["subjects"].append(
            {"sectionId": str(section.id), "name": section.subject.name, "code": section.subject.code,
             "credits": section.subject.credits,
             "finalGrade": float(enrollment.final_grade) if enrollment.final_grade is not None else None,
             "passed": enrollment.passed}
        )
    return list(by_period.values())


def _progress_summary(student: Student) -> dict:
    total = db.session.scalar(
        select(func.coalesce(func.sum(Subject.credits), 0))
        .join(ProgramCurriculum, ProgramCurriculum.subject_id == Subject.id)
        .where(ProgramCurriculum.program_id == student.program_id)
    ) or 0
    passed = db.session.scalar(
        select(func.coalesce(func.sum(Subject.credits), 0)).where(
            Subject.id.in_(
                select(CourseSection.subject_id)
                .join(Enrollment, Enrollment.section_id == CourseSection.id)
                .where(Enrollment.student_id == student.id, Enrollment.passed.is_(True))
            )
        )
    ) or 0
    return {"creditsPassed": int(passed), "creditsTotal": int(total),
            "percent": round(100 * int(passed) / int(total), 1) if total else None}


def progress(principal: Principal) -> dict:
    student = _student(principal)
    statuses: dict[uuid.UUID, str] = {}
    grades: dict[uuid.UUID, float | None] = {}
    for subject_id, passed, final, is_current in db.session.execute(
        select(CourseSection.subject_id, Enrollment.passed, Enrollment.final_grade, AcademicPeriod.is_current)
        .join(Enrollment, Enrollment.section_id == CourseSection.id)
        .join(AcademicPeriod, AcademicPeriod.id == CourseSection.period_id)
        .where(Enrollment.student_id == student.id, Enrollment.status == "inscrito")
        .order_by(AcademicPeriod.starts_on)
    ):
        if passed:
            statuses[subject_id] = "aprobada"
        elif statuses.get(subject_id) != "aprobada":
            statuses[subject_id] = "cursando" if is_current or passed is None else "no_aprobada"
        if final is not None:
            grades[subject_id] = float(final)
    levels: dict[int, list[dict]] = defaultdict(list)
    for entry, subject in db.session.execute(
        select(ProgramCurriculum, Subject)
        .join(Subject, Subject.id == ProgramCurriculum.subject_id)
        .where(ProgramCurriculum.program_id == student.program_id)
        .order_by(ProgramCurriculum.semester_level, Subject.name)
    ):
        levels[entry.semester_level].append(
            {"code": subject.code, "name": subject.name, "credits": subject.credits, "required": entry.is_required,
             "status": statuses.get(subject.id, "pendiente"), "finalGrade": grades.get(subject.id)}
        )
    return {"summary": _progress_summary(student), "levels": [{"level": k, "subjects": v} for k, v in sorted(levels.items())]}
