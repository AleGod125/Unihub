"""Reports for the academic direction (rector, deans, directors) and the professor's dashboard.

Every query is narrowed by the caller's scope, so a dean only reads their
faculty and a director only their program.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import and_, case, func, or_, select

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
    Faculty,
    Grade,
    Meeting,
    Professor,
    Profile,
    Program,
    RoleAssignment,
    SectionMeeting,
    Student,
    StudentPeriodRecord,
    Subject,
    Submission,
    University,
    User,
)
from . import alert_service, rating_service
from .common import WEEKDAYS, meeting_dict, now, professor_person, section_meetings, upcoming_classes


def _dec(v) -> float | None:
    return None if v is None else round(float(v), 2)


# --- Student report --------------------------------------------------------------------


def student_report(principal: Principal, student_id: uuid.UUID, period: AcademicPeriod) -> dict:
    row = db.session.execute(
        select(Student, Profile, User, Program, Faculty)
        .join(Profile, Profile.id == Student.profile_id)
        .outerjoin(User, User.profile_id == Profile.id)
        .join(Program, Program.id == Student.program_id)
        .join(Faculty, Faculty.id == Program.faculty_id)
        .where(Student.id == student_id, principal.scope.student_filter())
    ).first()
    if not row:
        raise NotFound("No existe ese estudiante dentro de tu alcance.")
    student, profile, user, program, faculty = row
    # A professor sees only the groups they teach this student in.
    section_clause = None
    if not (principal.scope.whole_university or principal.scope.faculty_ids or principal.scope.program_ids):
        section_clause = CourseSection.professor_id == principal.scope.professor_id
    stmt = (
        select(CourseSection, Enrollment)
        .join(Enrollment, Enrollment.section_id == CourseSection.id)
        .where(Enrollment.student_id == student.id, Enrollment.status == "inscrito", CourseSection.period_id == period.id)
    )
    if section_clause is not None:
        stmt = stmt.where(section_clause)
    pairs = db.session.execute(stmt).all()
    eids = [e.id for _, e in pairs]
    averages = dict(
        db.session.execute(
            select(Grade.enrollment_id, func.sum(Grade.score * Assessment.weight) / func.nullif(func.sum(Assessment.weight), 0))
            .join(Assessment, Assessment.id == Grade.assessment_id)
            .where(Grade.enrollment_id.in_(eids))
            .group_by(Grade.enrollment_id)
        ).all()
    ) if eids else {}
    attendance = {
        eid: (round(100 * a / n, 1) if n else None)
        for eid, n, a in db.session.execute(
            select(Attendance.enrollment_id, func.count(),
                   func.sum(case((Attendance.status.in_(("presente", "tarde", "justificada")), 1), else_=0)))
            .where(Attendance.enrollment_id.in_(eids))
            .group_by(Attendance.enrollment_id)
        )
    } if eids else {}
    meetings = section_meetings(s.id for s, _ in pairs)
    subjects = []
    timetable = []
    for s, e in pairs:
        subjects.append(
            {"sectionId": str(s.id), "subject": s.subject.name, "code": s.subject.code, "credits": s.subject.credits,
             "groupCode": s.group_code, "professor": professor_person(s.professor_id),
             "average": _dec(averages.get(e.id)), "finalGrade": _dec(e.final_grade), "attendanceRate": attendance.get(e.id)}
        )
        for m in meetings[s.id]:
            timetable.append({**meeting_dict(m), "subject": s.subject.name, "groupCode": s.group_code})
    evolution = [
        {"period": per.code, "level": r.semester_level, "status": r.status, "gpa": _dec(r.period_gpa),
         "creditsAttempted": r.credits_attempted, "creditsPassed": r.credits_passed}
        for r, per in db.session.execute(
            select(StudentPeriodRecord, AcademicPeriod)
            .join(AcademicPeriod, AcademicPeriod.id == StudentPeriodRecord.period_id)
            .where(StudentPeriodRecord.student_id == student.id)
            .order_by(AcademicPeriod.starts_on)
        )
    ] if section_clause is None else []
    graded = [(averages[e.id], s.subject.credits) for s, e in pairs if averages.get(e.id) is not None]
    university = db.session.get(University, principal.user.university_id)
    return {
        "id": str(student.id),
        "userId": str(user.id) if user else None,
        "name": profile.full_name,
        "email": user.email if user else None,
        "code": student.student_code,
        "program": {"id": str(program.id), "name": program.name},
        "faculty": {"id": str(faculty.id), "name": faculty.name},
        "level": student.current_level,
        "status": student.status,
        "period": period.code,
        "subjects": subjects,
        "timetable": timetable,
        "semesterAverage": round(sum(float(a) * c for a, c in graded) / sum(c for _, c in graded), 2) if graded else None,
        "evolution": evolution,
        "alerts": alert_service.signals(university, period, [student.id], section_clause).get(student.id, []),
    }


# --- Professors --------------------------------------------------------------------------


def _professor_clause(principal: Principal, faculty_id: uuid.UUID | None, program_id: uuid.UUID | None):
    scope = principal.scope
    clauses = [Professor.university_id == principal.user.university_id]
    if faculty_id:
        clauses.append(Professor.faculty_id == faculty_id)
    if program_id:
        clauses.append(Professor.id.in_(select(CourseSection.professor_id).where(CourseSection.program_id == program_id)))
    if scope.whole_university:
        return and_(*clauses)
    visible = []
    if scope.faculty_ids:
        visible.append(Professor.faculty_id.in_(scope.faculty_ids))
    if scope.program_ids:
        visible.append(Professor.id.in_(select(CourseSection.professor_id).where(CourseSection.program_id.in_(scope.program_ids))))
        visible.append(Professor.faculty_id.in_(select(Program.faculty_id).where(Program.id.in_(scope.program_ids))))
    if not visible:
        raise Forbidden("No tienes acceso al listado de profesores.")
    return and_(*clauses, or_(*visible))


def professors_report(principal: Principal, period: AcademicPeriod, *, faculty_id: uuid.UUID | None = None,
                      program_id: uuid.UUID | None = None, query: str | None = None) -> list[dict]:
    stmt = (
        select(Professor, Profile, User)
        .join(Profile, Profile.id == Professor.profile_id)
        .outerjoin(User, User.profile_id == Profile.id)
        .where(_professor_clause(principal, faculty_id, program_id), Professor.is_active)
        .order_by(Profile.first_surname, Profile.given_names)
    )
    if query:
        like = f"%{query.strip().lower()}%"
        stmt = stmt.where(func.lower(Profile.given_names + " " + Profile.first_surname).like(like) | func.lower(User.email).like(like))
    rows = db.session.execute(stmt).all()
    ids = [p.id for p, _, _ in rows]
    load: dict[uuid.UUID, dict] = defaultdict(lambda: {"sections": 0, "students": 0, "subjects": set(), "programs": set(), "hours": 0.0})
    if ids:
        sections = db.session.execute(
            select(CourseSection, Subject.name, Program.name)
            .join(Subject, Subject.id == CourseSection.subject_id)
            .join(Program, Program.id == CourseSection.program_id)
            .where(CourseSection.professor_id.in_(ids), CourseSection.period_id == period.id)
        ).all()
        counts = dict(
            db.session.execute(
                select(Enrollment.section_id, func.count())
                .where(Enrollment.section_id.in_([s.id for s, _, _ in sections]), Enrollment.status == "inscrito")
                .group_by(Enrollment.section_id)
            ).all()
        ) if sections else {}
        meetings = section_meetings(s.id for s, _, _ in sections)
        for s, subject, program in sections:
            entry = load[s.professor_id]
            entry["sections"] += 1
            entry["students"] += int(counts.get(s.id, 0))
            entry["subjects"].add(subject)
            entry["programs"].add(program)
            entry["hours"] += sum(
                (datetime.combine(date.min, m.ends_at) - datetime.combine(date.min, m.starts_at)).seconds / 3600 for m in meetings[s.id]
            )
    ratings = rating_service.summaries(principal.user.university_id, ids)
    result = []
    for p, profile, user in rows:
        entry = load.get(p.id, {"sections": 0, "students": 0, "subjects": set(), "programs": set(), "hours": 0.0})
        result.append(
            {
                "id": str(p.id), "name": profile.full_name, "email": user.email if user else None,
                "userId": str(user.id) if user else None,
                "degree": p.academic_degree, "employment": p.employment,
                "sections": entry["sections"], "students": entry["students"], "weeklyHours": round(entry["hours"], 1),
                "subjects": sorted(entry["subjects"]), "programs": sorted(entry["programs"]),
                "rating": ratings.get(p.id),
            }
        )
    return result


def professor_report(principal: Principal, professor_id: uuid.UUID, period: AcademicPeriod) -> dict:
    row = db.session.execute(
        select(Professor, Profile, User, Faculty)
        .join(Profile, Profile.id == Professor.profile_id)
        .outerjoin(User, User.profile_id == Profile.id)
        .join(Faculty, Faculty.id == Professor.faculty_id)
        .where(Professor.id == professor_id, _professor_clause(principal, None, None))
    ).first()
    if not row:
        raise NotFound("No existe ese profesor dentro de tu alcance.")
    professor, profile, user, faculty = row
    sections = db.session.execute(
        select(CourseSection, Subject, Program)
        .join(Subject, Subject.id == CourseSection.subject_id)
        .join(Program, Program.id == CourseSection.program_id)
        .where(CourseSection.professor_id == professor.id, CourseSection.period_id == period.id)
        .order_by(Subject.name)
    ).all()
    sids = [s.id for s, _, _ in sections]
    counts = dict(db.session.execute(
        select(Enrollment.section_id, func.count()).where(Enrollment.section_id.in_(sids), Enrollment.status == "inscrito").group_by(Enrollment.section_id)
    ).all()) if sids else {}
    avgs = dict(db.session.execute(
        select(Enrollment.section_id, func.avg(Enrollment.final_grade)).where(Enrollment.section_id.in_(sids)).group_by(Enrollment.section_id)
    ).all()) if sids else {}
    meetings = section_meetings(sids)
    try:
        ratings = rating_service.professor_ratings(principal, professor.id)
    except Forbidden:
        ratings = None
    return {
        "id": str(professor.id), "userId": str(user.id) if user else None, "name": profile.full_name,
        "email": user.email if user else None, "faculty": {"id": str(faculty.id), "name": faculty.name},
        "degree": professor.academic_degree, "employment": professor.employment, "hiredOn": professor.hired_on.isoformat(),
        "period": period.code,
        "sections": [
            {"id": str(s.id), "subject": subj.name, "code": subj.code, "groupCode": s.group_code, "program": prog.name,
             "students": int(counts.get(s.id, 0)), "finalAverage": _dec(avgs.get(s.id)), "status": s.status,
             "meetings": [meeting_dict(m) for m in meetings[s.id]]}
            for s, subj, prog in sections
        ],
        "ratings": ratings,
    }


# --- Program insights (director, dean, rector) ------------------------------------------


def program_insights(principal: Principal, program_id: uuid.UUID, period: AcademicPeriod) -> dict:
    program = db.session.get(Program, program_id)
    if not program or not principal.scope.allows_program(program):
        raise NotFound("No existe ese programa dentro de tu alcance.")
    distribution = [
        {"level": level, "students": int(n)}
        for level, n in db.session.execute(
            select(StudentPeriodRecord.semester_level, func.count())
            .where(StudentPeriodRecord.program_id == program.id, StudentPeriodRecord.period_id == period.id,
                   StudentPeriodRecord.status == "activo")
            .group_by(StudentPeriodRecord.semester_level)
            .order_by(StudentPeriodRecord.semester_level)
        )
    ]
    # Difficulty: share of failed final grades per subject in the most recent closed period with results.
    closed = db.session.scalar(
        select(AcademicPeriod)
        .where(AcademicPeriod.university_id == program.faculty.university_id, AcademicPeriod.starts_on <= period.starts_on,
               AcademicPeriod.id.in_(select(CourseSection.period_id).join(Enrollment, Enrollment.section_id == CourseSection.id)
                                     .where(CourseSection.program_id == program.id, Enrollment.passed.is_not(None))))
        .order_by(AcademicPeriod.starts_on.desc())
        .limit(1)
    )
    difficult = []
    if closed:
        for name, total, failed, avg in db.session.execute(
            select(Subject.name, func.count(), func.sum(case((Enrollment.passed.is_(False), 1), else_=0)), func.avg(Enrollment.final_grade))
            .join(CourseSection, CourseSection.subject_id == Subject.id)
            .join(Enrollment, Enrollment.section_id == CourseSection.id)
            .where(CourseSection.program_id == program.id, CourseSection.period_id == closed.id, Enrollment.passed.is_not(None))
            .group_by(Subject.name)
            .having(func.count() >= 5)
            .order_by((func.sum(case((Enrollment.passed.is_(False), 1), else_=0)) * 1.0 / func.count()).desc())
            .limit(6)
        ):
            difficult.append({"subject": name, "students": int(total), "failRate": round(100 * int(failed) / int(total), 1), "average": _dec(avg)})
    active_groups = int(db.session.scalar(
        select(func.count()).select_from(CourseSection).where(CourseSection.program_id == program.id, CourseSection.period_id == period.id,
                                                              CourseSection.status == "publicado")
    ) or 0)
    subjects = int(db.session.scalar(
        select(func.count()).select_from(Subject).where(Subject.id.in_(
            select(CourseSection.subject_id).where(CourseSection.program_id == program.id, CourseSection.period_id == period.id)))
    ) or 0)
    professors = professors_report(principal, period, program_id=program.id)
    teaching = [p for p in professors if p["sections"]]
    rated = sorted([p for p in professors if p["rating"] and p["rating"]["enough"]], key=lambda p: -p["rating"]["average"])[:5]
    university = db.session.get(University, principal.user.university_id)
    alerts = alert_service.alerts(university, period, Student.program_id == program.id, limit=10)
    director = db.session.execute(
        select(Profile, User)
        .join(User, User.profile_id == Profile.id)
        .join(RoleAssignment, RoleAssignment.user_id == User.id)
        .where(RoleAssignment.role == "director", RoleAssignment.program_id == program.id, RoleAssignment.ends_on.is_(None))
    ).first()
    return {
        "program": {"id": str(program.id), "name": program.name, "faculty": program.faculty.name},
        "director": {"name": director[0].full_name, "email": director[1].email, "userId": str(director[1].id)} if director else None,
        "period": period.code,
        "distribution": distribution,
        "activeGroups": active_groups,
        "subjectsOffered": subjects,
        "professorsTeaching": len(teaching),
        "difficultSubjects": {"period": closed.code if closed else None, "items": difficult},
        "topRated": [{"id": p["id"], "name": p["name"], "average": p["rating"]["average"], "count": p["rating"]["count"]} for p in rated],
        "ratingsNote": "Solo se muestran profesores con suficientes valoraciones. La valoración es percepción estudiantil, no un indicador absoluto.",
        "alerts": alerts,
    }


def faculty_directors(principal: Principal, faculty_id: uuid.UUID) -> list[dict]:
    faculty = db.session.get(Faculty, faculty_id)
    if not faculty or not principal.scope.allows_faculty(faculty):
        raise NotFound("No existe esa facultad dentro de tu alcance.")
    rows = db.session.execute(
        select(Program, Profile, User)
        .outerjoin(RoleAssignment, and_(RoleAssignment.program_id == Program.id, RoleAssignment.role == "director", RoleAssignment.ends_on.is_(None)))
        .outerjoin(User, User.id == RoleAssignment.user_id)
        .outerjoin(Profile, Profile.id == User.profile_id)
        .where(Program.faculty_id == faculty.id)
        .order_by(Program.name)
    ).all()
    return [
        {"program": {"id": str(p.id), "name": p.name, "code": p.code},
         "director": {"name": prof.full_name, "email": u.email, "userId": str(u.id)} if u else None}
        for p, prof, u in rows
    ]


# --- Professor dashboard ------------------------------------------------------------------


def teaching_dashboard(principal: Principal) -> dict:
    professor_id = principal.scope.professor_id
    if not professor_id:
        raise Forbidden("Este tablero es solo para profesores.")
    period = db.session.scalar(
        select(AcademicPeriod).where(AcademicPeriod.university_id == principal.user.university_id, AcademicPeriod.is_current.is_(True))
    )
    university = db.session.get(University, principal.user.university_id)
    if not period:
        return {"period": None, "groups": [], "timetable": [], "nextClasses": [], "toReview": [], "deadlines": [], "meetings": [], "alerts": None}
    sections = list(db.session.scalars(
        select(CourseSection).where(CourseSection.professor_id == professor_id, CourseSection.period_id == period.id)
    ))
    sids = [s.id for s in sections]
    meetings = section_meetings(sids)
    counts = dict(db.session.execute(
        select(Enrollment.section_id, func.count()).where(Enrollment.section_id.in_(sids), Enrollment.status == "inscrito").group_by(Enrollment.section_id)
    ).all()) if sids else {}
    averages = dict(db.session.execute(
        select(Assessment.section_id, func.sum(Grade.score * Assessment.weight) / func.nullif(func.sum(Assessment.weight), 0))
        .join(Grade, Grade.assessment_id == Assessment.id)
        .where(Assessment.section_id.in_(sids))
        .group_by(Assessment.section_id)
    ).all()) if sids else {}
    attendance = {
        sid: (round(100 * a / n, 1) if n else None)
        for sid, n, a in db.session.execute(
            select(Attendance.section_id, func.count(),
                   func.sum(case((Attendance.status.in_(("presente", "tarde", "justificada")), 1), else_=0)))
            .where(Attendance.section_id.in_(sids), Attendance.session_date >= date.today() - timedelta(days=21))
            .group_by(Attendance.section_id)
        )
    } if sids else {}
    programs = {p.id: p.name for p in db.session.scalars(select(Program).where(Program.id.in_({s.program_id for s in sections})))} if sections else {}
    groups = [
        {"id": str(s.id), "subject": s.subject.name, "code": s.subject.code, "groupCode": s.group_code,
         "program": programs.get(s.program_id), "students": int(counts.get(s.id, 0)), "status": s.status,
         "average": _dec(averages.get(s.id)), "recentAttendance": attendance.get(s.id),
         "meetings": [meeting_dict(m) for m in meetings[s.id]]}
        for s in sorted(sections, key=lambda s: s.subject.name)
    ]
    timetable = [
        {**meeting_dict(m), "subject": s.subject.name, "sectionId": str(s.id), "groupCode": s.group_code}
        for s in sections for m in meetings[s.id]
    ]
    next_classes = upcoming_classes(sections, meetings)
    to_review = [
        {"activityId": str(a.id), "title": a.title, "sectionId": str(a.section_id), "pending": int(n)}
        for a, n in db.session.execute(
            select(Activity, func.count(Submission.id))
            .join(Submission, Submission.activity_id == Activity.id)
            .where(Activity.section_id.in_(sids), Submission.status == "entregada")
            .group_by(Activity.id)
            .order_by(Activity.due_at)
        )
    ] if sids else []
    deadlines = [
        {"activityId": str(a.id), "title": a.title, "dueAt": a.due_at.isoformat(), "sectionId": str(a.section_id)}
        for a in db.session.scalars(
            select(Activity).where(Activity.section_id.in_(sids), Activity.status == "publicada", Activity.due_at >= now(),
                                   Activity.due_at <= now() + timedelta(days=14)).order_by(Activity.due_at)
        )
    ] if sids else []
    upcoming = [
        {"id": str(m.id), "title": m.title, "startsAt": m.starts_at.isoformat(), "mode": m.mode, "sectionId": str(m.section_id)}
        for m in db.session.scalars(
            select(Meeting).where(Meeting.section_id.in_(sids), Meeting.status == "programada", Meeting.starts_at >= now())
            .order_by(Meeting.starts_at).limit(6)
        )
    ] if sids else []
    alerts = alert_service.alerts(
        university, period, Student.id.in_(select(Enrollment.student_id).where(Enrollment.section_id.in_(sids))),
        CourseSection.professor_id == professor_id, limit=12,
    ) if sids else None
    return {
        "period": {"code": period.code, "endsOn": period.ends_on.isoformat()},
        "groups": groups, "timetable": timetable, "nextClasses": next_classes[:8],
        "toReview": to_review, "deadlines": deadlines, "meetings": upcoming, "alerts": alerts,
        "ratings": rating_service.summaries(principal.user.university_id, [professor_id])[professor_id],
    }
