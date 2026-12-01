"""Academic operation: offer (director), enrolment (student), teaching (professor),
coursework, the student's space, ratings and reports for the academic direction.

Each endpoint checks a permission and then the caller's relation to the
resource inside the service, so changing an id in the URL is never enough.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request, send_file

from ..auth.decorators import login_required, require_permission
from ..auth.sessions import current_principal
from ..core.errors import ApiError
from ..extensions import db
from ..models import Student, University
from ..schemas.requests import (
    ActivityIn,
    ActivityPatch,
    AssessmentIn,
    AssessmentPatch,
    AttendanceIn,
    EnrollmentSelection,
    GradesIn,
    MeetingIn,
    RatingIn,
    SectionCreate,
    SectionUpdate,
    SessionIn,
    SubmissionReview,
)
from ..services import (
    alert_service,
    coursework_service,
    enrollment_service,
    offer_service,
    rating_service,
    report_service,
    student_portal_service,
    teaching_service,
)
from ..services.periods import resolve_period
from ._helpers import json_body, optional_uuid, requested_period

bp = Blueprint("academic", __name__)


def _ok(payload, status: int = 200):
    db.session.commit()
    return jsonify(payload), status


# --- Offer -------------------------------------------------------------------------


@bp.get("/offer")
@require_permission("offer.read")
def get_offer():
    program_id = optional_uuid("programId")
    if not program_id:
        raise ApiError("missing_field", "Indica el programa.", 422)
    return jsonify(offer_service.program_offer(current_principal(), program_id, requested_period()))


@bp.post("/offer/sections")
@require_permission("offer.read")
def create_section():
    body = SectionCreate.model_validate(json_body())
    principal = current_principal()
    period = resolve_period(principal.user.university_id, body.period)
    section = offer_service.create_section(
        principal, body.program_id, period, subject_id=body.subject_id, capacity=body.capacity, professor_id=body.professor_id,
        modality=body.modality, meetings=[m.model_dump(by_alias=True) for m in body.meetings],
    )
    return _ok(offer_service.section_summary(section), 201)


@bp.patch("/offer/sections/<uuid:section_id>")
@require_permission("offer.read")
def update_section(section_id: uuid.UUID):
    raw = json_body()
    body = SectionUpdate.model_validate(raw)
    section = offer_service.update_section(
        current_principal(), section_id, capacity=body.capacity, professor_id=body.professor_id,
        professor_set="professorId" in raw, modality=body.modality,
        meetings=[m.model_dump(by_alias=True) for m in body.meetings] if body.meetings is not None else None,
    )
    return _ok(offer_service.section_summary(section))


@bp.post("/offer/sections/<uuid:section_id>/publish")
@require_permission("offer.read")
def publish_section(section_id: uuid.UUID):
    return _ok(offer_service.section_summary(offer_service.publish_section(current_principal(), section_id)))


@bp.delete("/offer/sections/<uuid:section_id>")
@require_permission("offer.read")
def delete_section(section_id: uuid.UUID):
    offer_service.delete_section(current_principal(), section_id)
    return _ok({"status": "deleted"})


# --- Enrolment (student) ---------------------------------------------------------------


@bp.get("/enrollment/offer")
@require_permission("enrollment.self")
def enrollment_offer():
    return jsonify(enrollment_service.offer(current_principal()))


@bp.get("/me/enrollment/standing")
@require_permission("enrollment.self")
def enrollment_standing():
    return jsonify(enrollment_service.standing(current_principal()))


@bp.post("/enrollment/validate")
@require_permission("enrollment.self")
def enrollment_validate():
    body = EnrollmentSelection.model_validate(json_body())
    return jsonify(enrollment_service.validate(current_principal(), body.section_ids))


@bp.post("/enrollment/confirm")
@require_permission("enrollment.self")
def enrollment_confirm():
    body = EnrollmentSelection.model_validate(json_body())
    return _ok(enrollment_service.confirm(current_principal(), body.section_ids), 201)


# --- Sections (any role with access to the group) --------------------------------------


@bp.get("/sections/<uuid:section_id>")
@login_required
def section_detail(section_id: uuid.UUID):
    return jsonify(teaching_service.section_detail(current_principal(), section_id))


@bp.get("/sections/<uuid:section_id>/students")
@require_permission("sections.read")
def section_students(section_id: uuid.UUID):
    return jsonify(teaching_service.roster(current_principal(), section_id))


@bp.get("/sections/<uuid:section_id>/gradebook")
@require_permission("sections.read")
def gradebook(section_id: uuid.UUID):
    return jsonify(teaching_service.gradebook(current_principal(), section_id))


@bp.post("/sections/<uuid:section_id>/assessments")
@require_permission("teaching.manage")
def create_assessment(section_id: uuid.UUID):
    body = AssessmentIn.model_validate(json_body())
    a = teaching_service.create_assessment(current_principal(), section_id, name=body.name, description=body.description,
                                           weight=body.weight, due_on=body.due_on)
    return _ok({"id": str(a.id)}, 201)


@bp.patch("/assessments/<uuid:assessment_id>")
@require_permission("teaching.manage")
def update_assessment(assessment_id: uuid.UUID):
    body = AssessmentPatch.model_validate(json_body())
    teaching_service.update_assessment(current_principal(), assessment_id, name=body.name, description=body.description,
                                       weight=body.weight, due_on=body.due_on)
    return _ok({"status": "updated"})


@bp.delete("/assessments/<uuid:assessment_id>")
@require_permission("teaching.manage")
def delete_assessment(assessment_id: uuid.UUID):
    teaching_service.delete_assessment(current_principal(), assessment_id)
    return _ok({"status": "deleted"})


@bp.put("/assessments/<uuid:assessment_id>/grades")
@require_permission("teaching.manage")
def record_grades(assessment_id: uuid.UUID):
    body = GradesIn.model_validate(json_body())
    changed = teaching_service.record_grades(current_principal(), assessment_id,
                                             [(g.enrollment_id, g.score) for g in body.grades], body.reason)
    return _ok({"changed": changed})


@bp.get("/assessments/<uuid:assessment_id>/history")
@require_permission("teaching.manage")
def grade_history(assessment_id: uuid.UUID):
    return jsonify(teaching_service.grade_history(current_principal(), assessment_id))


@bp.post("/assessments/<uuid:assessment_id>/publish")
@require_permission("teaching.manage")
def publish_assessment(assessment_id: uuid.UUID):
    teaching_service.publish_assessment(current_principal(), assessment_id)
    return _ok({"status": "published"})


@bp.get("/sections/<uuid:section_id>/sessions")
@require_permission("sections.read")
def list_sessions(section_id: uuid.UUID):
    return jsonify(teaching_service.sessions(current_principal(), section_id))


@bp.post("/sections/<uuid:section_id>/sessions")
@require_permission("teaching.manage")
def open_session(section_id: uuid.UUID):
    body = SessionIn.model_validate(json_body())
    s = teaching_service.open_session(current_principal(), section_id, body.session_date, body.topic)
    return _ok({"id": str(s.id)}, 201)


@bp.get("/sessions/<uuid:session_id>/attendance")
@require_permission("sections.read")
def get_attendance(session_id: uuid.UUID):
    return jsonify(teaching_service.session_attendance(current_principal(), session_id))


@bp.put("/sessions/<uuid:session_id>/attendance")
@require_permission("teaching.manage")
def put_attendance(session_id: uuid.UUID):
    body = AttendanceIn.model_validate(json_body())
    n = teaching_service.record_attendance(current_principal(), session_id, [(r.enrollment_id, r.status) for r in body.records])
    return _ok({"recorded": n})


@bp.get("/sections/<uuid:section_id>/meetings")
@login_required
def list_meetings(section_id: uuid.UUID):
    return jsonify(teaching_service.meetings(current_principal(), section_id))


@bp.post("/sections/<uuid:section_id>/meetings")
@require_permission("teaching.manage")
def create_meeting(section_id: uuid.UUID):
    body = MeetingIn.model_validate(json_body())
    meeting = teaching_service.create_meeting(
        current_principal(), section_id, title=body.title, description=body.description, starts_at=body.starts_at,
        duration_minutes=body.duration_minutes, mode=body.mode, location=body.location, join_url=body.join_url,
    )
    return _ok(meeting, 201)


@bp.post("/sections/<uuid:section_id>/meetings/now")
@require_permission("teaching.manage")
def start_meeting_now(section_id: uuid.UUID):
    return _ok(teaching_service.start_meeting_now(current_principal(), section_id), 201)


@bp.post("/meetings/<uuid:meeting_id>/cancel")
@require_permission("teaching.manage")
def cancel_meeting(meeting_id: uuid.UUID):
    return _ok(teaching_service.cancel_meeting(current_principal(), meeting_id))


@bp.post("/meetings/<uuid:meeting_id>/invite")
@require_permission("teaching.manage")
def create_guest_invite(meeting_id: uuid.UUID):
    token = teaching_service.create_guest_invite(current_principal(), meeting_id)
    base = current_app.config["APP_PUBLIC_URL"].rstrip("/")
    return _ok({"url": f"{base}/sala/invitado/{token}"})


@bp.delete("/meetings/<uuid:meeting_id>/invite")
@require_permission("teaching.manage")
def revoke_guest_invite(meeting_id: uuid.UUID):
    teaching_service.revoke_guest_invite(current_principal(), meeting_id)
    db.session.commit()
    return "", 204


@bp.get("/teaching/dashboard")
@require_permission("teaching.manage")
def teaching_dashboard():
    return jsonify(report_service.teaching_dashboard(current_principal()))


# --- Coursework -------------------------------------------------------------------------


@bp.get("/sections/<uuid:section_id>/activities")
@login_required
def list_activities(section_id: uuid.UUID):
    return jsonify(coursework_service.list_activities(current_principal(), section_id))


@bp.post("/sections/<uuid:section_id>/activities")
@require_permission("teaching.manage")
def create_activity(section_id: uuid.UUID):
    body = ActivityIn.model_validate(json_body())
    a = coursework_service.create_activity(
        current_principal(), section_id, kind=body.kind, title=body.title, description=body.description,
        instructions=body.instructions, publish_at=body.publish_at, due_at=body.due_at, max_score=body.max_score,
        publish=body.publish, accepts_files=body.accepts_files, accepts_text=body.accepts_text, cut=body.cut,
    )
    return _ok(coursework_service._activity_dict(a), 201)


@bp.get("/activities/<uuid:activity_id>")
@login_required
def activity_detail(activity_id: uuid.UUID):
    return jsonify(coursework_service.activity_detail(current_principal(), activity_id))


@bp.patch("/activities/<uuid:activity_id>")
@require_permission("teaching.manage")
def update_activity(activity_id: uuid.UUID):
    raw = json_body()
    body = ActivityPatch.model_validate(raw)
    fields = {k: v for k, v in body.model_dump().items() if k != "publish" and (v is not None)}
    for key, alias in (("publish_at", "publishAt"), ("due_at", "dueAt"), ("cut", "cut")):
        if alias in raw and raw[alias] is None:
            fields[key] = None
    fields["publish"] = body.publish
    a = coursework_service.update_activity(current_principal(), activity_id, fields)
    return _ok(coursework_service._activity_dict(a))


@bp.delete("/activities/<uuid:activity_id>")
@require_permission("teaching.manage")
def delete_activity(activity_id: uuid.UUID):
    coursework_service.delete_activity(current_principal(), activity_id)
    return _ok({"status": "deleted"})


@bp.post("/activities/<uuid:activity_id>/files")
@require_permission("teaching.manage")
def attach_files(activity_id: uuid.UUID):
    return _ok(coursework_service.attach_activity_files(current_principal(), activity_id, request.files.getlist("files")), 201)


@bp.get("/activities/<uuid:activity_id>/submissions")
@require_permission("teaching.manage")
def activity_submissions(activity_id: uuid.UUID):
    return jsonify(coursework_service.activity_submissions(current_principal(), activity_id))


@bp.post("/activities/<uuid:activity_id>/submission")
@require_permission("coursework.self")
def submit(activity_id: uuid.UUID):
    return _ok(coursework_service.submit(current_principal(), activity_id, request.form.get("textAnswer"),
                                         request.files.getlist("files")), 201)


@bp.patch("/submissions/<uuid:submission_id>")
@require_permission("teaching.manage")
def review_submission(submission_id: uuid.UUID):
    body = SubmissionReview.model_validate(json_body())
    return _ok(coursework_service.review_submission(current_principal(), submission_id, body.score, body.feedback))


@bp.get("/files/<uuid:file_id>")
@login_required
def download(file_id: uuid.UUID):
    stored, path = coursework_service.authorised_file(current_principal(), file_id)
    return send_file(path, mimetype=stored.content_type, as_attachment=True, download_name=stored.original_name, max_age=0)


# --- The student's space ------------------------------------------------------------------


@bp.get("/me/schedule")
@require_permission("coursework.self")
def student_schedule():
    return jsonify(student_portal_service.schedule(current_principal(), request.args.get("periodId", type=uuid.UUID)))


@bp.get("/me/student/dashboard")
@require_permission("coursework.self")
def student_dashboard():
    return jsonify(student_portal_service.dashboard(current_principal()))


@bp.get("/me/courses/<uuid:section_id>")
@require_permission("coursework.self")
def course_space(section_id: uuid.UUID):
    return jsonify(student_portal_service.course_space(current_principal(), section_id))


@bp.get("/me/history")
@require_permission("coursework.self")
def student_history():
    return jsonify(student_portal_service.history(current_principal()))


@bp.get("/me/progress")
@require_permission("coursework.self")
def student_progress():
    return jsonify(student_portal_service.progress(current_principal()))


# --- Ratings ------------------------------------------------------------------------------


@bp.get("/ratings/pending")
@require_permission("ratings.submit")
def ratings_pending():
    return jsonify(rating_service.pending(current_principal()))


@bp.post("/ratings")
@require_permission("ratings.submit")
def rate():
    body = RatingIn.model_validate(json_body())
    rating_service.submit(current_principal(), body.professor_id, body.period_id, body.stars)
    return _ok({"status": "recorded"}, 201)


@bp.get("/ratings/professors/<uuid:professor_id>")
@login_required
def professor_ratings(professor_id: uuid.UUID):
    return jsonify(rating_service.professor_ratings(current_principal(), professor_id))


# --- Reports for the academic direction -------------------------------------------------------


@bp.get("/reports/students/<uuid:student_id>")
@require_permission("students.read")
def student_report(student_id: uuid.UUID):
    return jsonify(report_service.student_report(current_principal(), student_id, requested_period()))


@bp.get("/reports/professors")
@require_permission("professors.read")
def professors_report():
    return jsonify(report_service.professors_report(
        current_principal(), requested_period(), faculty_id=optional_uuid("facultyId"),
        program_id=optional_uuid("programId"), query=request.args.get("q"),
    ))


@bp.get("/reports/professors/<uuid:professor_id>")
@require_permission("professors.read")
def professor_report(professor_id: uuid.UUID):
    return jsonify(report_service.professor_report(current_principal(), professor_id, requested_period()))


@bp.get("/reports/programs/<uuid:program_id>/insights")
@require_permission("metrics.program")
def program_insights(program_id: uuid.UUID):
    return jsonify(report_service.program_insights(current_principal(), program_id, requested_period()))


@bp.get("/reports/faculties/<uuid:faculty_id>/directors")
@require_permission("metrics.faculty")
def faculty_directors(faculty_id: uuid.UUID):
    return jsonify(report_service.faculty_directors(current_principal(), faculty_id))


@bp.get("/alerts")
@require_permission("alerts.read")
def alerts():
    principal = current_principal()
    university = db.session.get(University, principal.user.university_id)
    clause = principal.scope.student_filter()
    program_id = optional_uuid("programId")
    faculty_id = optional_uuid("facultyId")
    from ..models import Program

    if program_id:
        clause = clause & (Student.program_id == program_id)
    if faculty_id:
        clause = clause & (Program.faculty_id == faculty_id)
    section_clause = None
    scope = principal.scope
    if scope.professor_id and not (scope.whole_university or scope.faculty_ids or scope.program_ids):
        from ..models import CourseSection

        section_clause = CourseSection.professor_id == scope.professor_id
    limit = min(200, max(1, request.args.get("limit", 50, type=int)))
    return jsonify(alert_service.alerts(university, requested_period(), clause, section_clause, limit))
