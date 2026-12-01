"""Activities (tasks, projects, material), student submissions and their files.

Files are written under a private storage root (never a public folder) with
a random name; the database keeps only that opaque key. Every download is
authorised here: activity files to whoever may see the group, submission
files only to their author and the group's professor.
"""
from __future__ import annotations

import hashlib
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from flask import current_app
from sqlalchemy import func, select
from werkzeug.datastructures import FileStorage

from ..auth.principal import Principal
from ..core.errors import ApiError, Forbidden, NotFound
from ..extensions import db
from ..models import (
    Activity,
    ActivityFile,
    CourseSection,
    Enrollment,
    Profile,
    StoredFile,
    Student,
    Submission,
    SubmissionFile,
    University,
    User,
)
from .common import get_section, notify, now, professor_user_id, student_user_ids

ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp",
    ".txt", ".csv", ".md", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip", ".py", ".java", ".ipynb",
}
MAX_FILES_PER_UPLOAD = 10


def _storage_root() -> Path:
    root = Path(os.getenv("UPLOAD_ROOT") or Path(current_app.instance_path) / "uploads")
    root.mkdir(parents=True, exist_ok=True)
    return root


def store_file(principal: Principal, upload: FileStorage) -> StoredFile:
    name = os.path.basename(upload.filename or "").strip()
    if not name:
        raise ApiError("invalid_file", "El archivo no tiene nombre.", 422)
    ext = os.path.splitext(name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ApiError("invalid_file_type", f"No se aceptan archivos {ext or 'sin extensión'}.", 422)
    university = db.session.get(University, principal.user.university_id)
    limit = int(university.max_upload_mb) * 1024 * 1024
    key = f"{university.id}/{uuid.uuid4().hex}"
    target = _storage_root() / key
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    size = 0
    try:
        with target.open("wb") as out:
            while chunk := upload.stream.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise ApiError("file_too_large", f"{name} supera el máximo de {university.max_upload_mb} MB.", 413)
                digest.update(chunk)
                out.write(chunk)
    except ApiError:
        target.unlink(missing_ok=True)
        raise
    if size == 0:
        target.unlink(missing_ok=True)
        raise ApiError("empty_file", f"{name} está vacío.", 422)
    stored = StoredFile(
        university_id=university.id, uploaded_by=principal.user.id, original_name=name[:255],
        content_type=(upload.mimetype or "application/octet-stream")[:120], size_bytes=size,
        storage_key=key, sha256=digest.hexdigest(),
    )
    db.session.add(stored)
    db.session.flush()
    return stored


def _file_dict(f: StoredFile) -> dict:
    return {"id": str(f.id), "name": f.original_name, "size": f.size_bytes, "contentType": f.content_type}


def _remove_file(f: StoredFile) -> None:
    (_storage_root() / f.storage_key).unlink(missing_ok=True)
    db.session.delete(f)


# --- Activities --------------------------------------------------------------------


def _visible_to_students(a: Activity) -> bool:
    return a.status == "publicada" and (a.publish_at is None or a.publish_at <= now())


def _activity(principal: Principal, activity_id: uuid.UUID, access: str = "view") -> tuple[Activity, CourseSection]:
    activity = db.session.get(Activity, activity_id)
    if not activity:
        raise NotFound("No existe esa actividad.")
    section, _ = get_section(principal, activity.section_id, access)
    if access == "view" and not principal.scope.teaches(section) and not _visible_to_students(activity):
        raise NotFound("No existe esa actividad.")
    return activity, section


def _activity_dict(a: Activity, extra: dict | None = None) -> dict:
    data = {
        "id": str(a.id),
        "sectionId": str(a.section_id),
        "kind": a.kind,
        "cut": a.cut,
        "title": a.title,
        "description": a.description,
        "instructions": a.instructions,
        "publishAt": a.publish_at.isoformat() if a.publish_at else None,
        "dueAt": a.due_at.isoformat() if a.due_at else None,
        "maxScore": float(a.max_score) if a.max_score is not None else None,
        "status": a.status,
        "acceptsFiles": a.accepts_files,
        "acceptsText": a.accepts_text,
        "files": [_file_dict(f) for f in a.files],
    }
    if extra:
        data.update(extra)
    return data


def _submission_dict(s: Submission | None, due_at: datetime | None) -> dict | None:
    if not s:
        return None
    return {
        "id": str(s.id),
        "textAnswer": s.text_answer,
        "submittedAt": s.submitted_at.isoformat(),
        "late": bool(due_at and s.submitted_at > due_at),
        "status": s.status,
        "score": float(s.score) if s.score is not None else None,
        "feedback": s.feedback,
        "reviewedAt": s.reviewed_at.isoformat() if s.reviewed_at else None,
        "files": [_file_dict(f) for f in s.files],
    }


def list_activities(principal: Principal, section_id: uuid.UUID) -> list[dict]:
    section, _ = get_section(principal, section_id, "view")
    teacher = principal.scope.teaches(section)
    activities = list(
        db.session.scalars(select(Activity).where(Activity.section_id == section.id).order_by(Activity.due_at.nulls_last(), Activity.created_at))
    )
    if not teacher:
        activities = [a for a in activities if _visible_to_students(a)]
    enrollment = principal.scope.enrolled_in(section)
    own = {}
    if enrollment:
        own = {s.activity_id: s for s in db.session.scalars(select(Submission).where(Submission.enrollment_id == enrollment.id))}
    counts = {}
    if teacher and activities:
        counts = {
            aid: (int(total), int(pending))
            for aid, total, pending in db.session.execute(
                select(Submission.activity_id, func.count(), func.count().filter(Submission.status == "entregada"))
                .where(Submission.activity_id.in_([a.id for a in activities]))
                .group_by(Submission.activity_id)
            )
        }
    result = []
    for a in activities:
        extra: dict = {}
        if teacher:
            total, pending = counts.get(a.id, (0, 0))
            extra = {"submissions": total, "pendingReview": pending}
        if enrollment:
            extra = {"mySubmission": _submission_dict(own.get(a.id), a.due_at)}
        result.append(_activity_dict(a, extra))
    return result


def _validated_dates(publish_at: datetime | None, due_at: datetime | None) -> tuple[datetime | None, datetime | None]:
    publish_at = publish_at.replace(tzinfo=timezone.utc) if publish_at and publish_at.tzinfo is None else publish_at
    due_at = due_at.replace(tzinfo=timezone.utc) if due_at and due_at.tzinfo is None else due_at
    if publish_at and due_at and due_at <= publish_at:
        raise ApiError("invalid_dates", "La fecha límite debe ser posterior a la de publicación.", 422)
    return publish_at, due_at


def create_activity(principal: Principal, section_id: uuid.UUID, *, kind: str, title: str, description: str | None,
                    instructions: str | None, publish_at: datetime | None, due_at: datetime | None, max_score: Decimal | None,
                    publish: bool, accepts_files: bool, accepts_text: bool, cut: int | None = None) -> Activity:
    section, _ = get_section(principal, section_id, "teach")
    publish_at, due_at = _validated_dates(publish_at, due_at)
    if kind == "material":
        due_at, max_score, accepts_files, accepts_text = None, None, False, False
    activity = Activity(
        section_id=section.id, created_by=principal.user.id, kind=kind, title=title.strip(), description=description,
        instructions=instructions, publish_at=publish_at, due_at=due_at, max_score=max_score, cut=cut,
        status="publicada" if publish else "borrador", accepts_files=accepts_files, accepts_text=accepts_text,
    )
    db.session.add(activity)
    db.session.flush()
    if publish:
        _announce(activity, section)
    return activity


def _announce(activity: Activity, section: CourseSection) -> None:
    label = {"tarea": "Nueva tarea", "proyecto": "Nuevo proyecto", "material": "Nuevo material"}[activity.kind]
    notify(student_user_ids(section.id), "actividad", f"{label}: {activity.title}",
           f"{section.subject.name}, grupo {section.group_code}.", f"/estudiante/asignaturas/{section.id}")


def update_activity(principal: Principal, activity_id: uuid.UUID, fields: dict) -> Activity:
    activity, section = _activity(principal, activity_id, "teach")
    publish_at, due_at = _validated_dates(fields.get("publish_at", activity.publish_at), fields.get("due_at", activity.due_at))
    for key in ("title", "description", "instructions", "max_score", "accepts_files", "accepts_text"):
        if key in fields and fields[key] is not None:
            setattr(activity, key, fields[key].strip() if key == "title" else fields[key])
    activity.publish_at, activity.due_at = publish_at, due_at
    if "cut" in fields:
        activity.cut = fields["cut"]
    was_draft = activity.status == "borrador"
    if fields.get("publish") and was_draft:
        activity.status = "publicada"
    db.session.flush()
    if fields.get("publish") and was_draft:
        _announce(activity, section)
    return activity


def delete_activity(principal: Principal, activity_id: uuid.UUID) -> None:
    activity, _ = _activity(principal, activity_id, "teach")
    if db.session.scalar(select(func.count()).select_from(Submission).where(Submission.activity_id == activity.id)):
        raise ApiError("activity_has_submissions", "La actividad ya tiene entregas; no se puede eliminar.", 409)
    files = list(activity.files)
    db.session.delete(activity)
    db.session.flush()
    for f in files:
        _remove_file(f)
    db.session.flush()


def attach_activity_files(principal: Principal, activity_id: uuid.UUID, uploads: list[FileStorage]) -> list[dict]:
    activity, _ = _activity(principal, activity_id, "teach")
    if not uploads or len(uploads) > MAX_FILES_PER_UPLOAD:
        raise ApiError("invalid_files", f"Adjunta entre 1 y {MAX_FILES_PER_UPLOAD} archivos.", 422)
    stored = [store_file(principal, u) for u in uploads]
    for f in stored:
        db.session.add(ActivityFile(activity_id=activity.id, file_id=f.id))
    db.session.flush()
    return [_file_dict(f) for f in stored]


def activity_detail(principal: Principal, activity_id: uuid.UUID) -> dict:
    activity, section = _activity(principal, activity_id, "view")
    enrollment = principal.scope.enrolled_in(section)
    extra = {"subject": section.subject.name, "groupCode": section.group_code}
    if enrollment:
        mine = db.session.scalar(
            select(Submission).where(Submission.activity_id == activity.id, Submission.enrollment_id == enrollment.id)
        )
        extra["mySubmission"] = _submission_dict(mine, activity.due_at)
    return _activity_dict(activity, extra)


# --- Submissions ----------------------------------------------------------------------


def submit(principal: Principal, activity_id: uuid.UUID, text_answer: str | None, uploads: list[FileStorage]) -> dict:
    activity, section = _activity(principal, activity_id, "view")
    enrollment = principal.scope.enrolled_in(section)
    if not enrollment:
        raise Forbidden("Solo los estudiantes inscritos en el grupo pueden entregar.")
    if activity.kind == "material":
        raise ApiError("not_submittable", "Este material no requiere entrega.", 422)
    text_answer = (text_answer or "").strip() or None
    if text_answer and not activity.accepts_text:
        raise ApiError("text_not_allowed", "Esta actividad solo acepta archivos.", 422)
    if uploads and not activity.accepts_files:
        raise ApiError("files_not_allowed", "Esta actividad solo acepta respuesta escrita.", 422)
    if not text_answer and not uploads:
        raise ApiError("empty_submission", "Escribe una respuesta o adjunta al menos un archivo.", 422)
    if len(uploads) > MAX_FILES_PER_UPLOAD:
        raise ApiError("invalid_files", f"Adjunta como máximo {MAX_FILES_PER_UPLOAD} archivos.", 422)
    submission = db.session.scalar(
        select(Submission).where(Submission.activity_id == activity.id, Submission.enrollment_id == enrollment.id).with_for_update()
    )
    if submission and submission.status == "revisada":
        raise ApiError("already_reviewed", "Tu entrega ya fue revisada; no se puede reemplazar.", 409)
    stored = [store_file(principal, u) for u in uploads]
    if submission:
        old_files = list(submission.files)
        submission.files.clear()
        db.session.flush()
        for f in old_files:
            _remove_file(f)
        submission.text_answer = text_answer
        submission.submitted_at = now()
    else:
        submission = Submission(activity_id=activity.id, enrollment_id=enrollment.id, text_answer=text_answer, submitted_at=now())
        db.session.add(submission)
        db.session.flush()
    for f in stored:
        db.session.add(SubmissionFile(submission_id=submission.id, file_id=f.id))
    db.session.flush()
    db.session.refresh(submission)
    return _submission_dict(submission, activity.due_at)


def activity_submissions(principal: Principal, activity_id: uuid.UUID) -> dict:
    activity, section = _activity(principal, activity_id, "teach")
    subs = {s.enrollment_id: s for s in db.session.scalars(select(Submission).where(Submission.activity_id == activity.id))}
    rows = db.session.execute(
        select(Enrollment, Student, Profile)
        .join(Student, Student.id == Enrollment.student_id)
        .join(Profile, Profile.id == Student.profile_id)
        .where(Enrollment.section_id == section.id, Enrollment.status == "inscrito")
        .order_by(Profile.first_surname, Profile.given_names)
    ).all()
    students = []
    for e, st, p in rows:
        s = subs.get(e.id)
        students.append({"enrollmentId": str(e.id), "code": st.student_code, "name": p.full_name,
                         "submission": _submission_dict(s, activity.due_at)})
    overdue = activity.due_at is not None and activity.due_at < now()
    return {
        "activity": _activity_dict(activity),
        "students": students,
        "summary": {
            "submitted": len(subs),
            "reviewed": sum(1 for s in subs.values() if s.status == "revisada"),
            "late": sum(1 for s in subs.values() if activity.due_at and s.submitted_at > activity.due_at),
            "missing": (len(students) - len(subs)) if overdue else None,
        },
    }


def review_submission(principal: Principal, submission_id: uuid.UUID, score: Decimal | None, feedback: str | None) -> dict:
    submission = db.session.get(Submission, submission_id)
    if not submission:
        raise NotFound("No existe esa entrega.")
    activity, section = _activity(principal, submission.activity_id, "teach")
    if score is not None:
        top = activity.max_score if activity.max_score is not None else Decimal("5")
        if not (Decimal("0") <= score <= top):
            raise ApiError("invalid_score", f"La calificación debe estar entre 0 y {top}.", 422)
    submission.score = score
    submission.feedback = (feedback or "").strip() or None
    submission.status = "revisada"
    submission.reviewed_at = now()
    submission.reviewed_by = principal.user.id
    db.session.flush()
    student_user = db.session.scalar(
        select(User.id)
        .join(Profile, Profile.id == User.profile_id)
        .join(Student, Student.profile_id == Profile.id)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .where(Enrollment.id == submission.enrollment_id)
    )
    notify([student_user], "entrega", f"Tu entrega fue revisada: {activity.title}",
           f"{section.subject.name}, grupo {section.group_code}.", f"/estudiante/asignaturas/{section.id}")
    return _submission_dict(submission, activity.due_at)


# --- Downloads ------------------------------------------------------------------------


def authorised_file(principal: Principal, file_id: uuid.UUID) -> tuple[StoredFile, Path]:
    stored = db.session.get(StoredFile, file_id)
    if not stored or stored.university_id != principal.user.university_id:
        raise NotFound("No existe ese archivo.")
    allowed = stored.uploaded_by == principal.user.id
    if not allowed:
        activity_id = db.session.scalar(select(ActivityFile.activity_id).where(ActivityFile.file_id == stored.id))
        if activity_id:
            try:
                _activity(principal, activity_id, "view")
                allowed = True
            except (Forbidden, NotFound):
                allowed = False
    if not allowed:
        row = db.session.execute(
            select(Submission, Enrollment, CourseSection)
            .join(SubmissionFile, SubmissionFile.submission_id == Submission.id)
            .join(Enrollment, Enrollment.id == Submission.enrollment_id)
            .join(CourseSection, CourseSection.id == Enrollment.section_id)
            .where(SubmissionFile.file_id == stored.id)
        ).first()
        if row:
            _, enrollment, section = row
            allowed = principal.scope.teaches(section) or enrollment.student_id == principal.scope.student_id
    if not allowed:
        raise Forbidden("No tienes acceso a este archivo.")
    path = _storage_root() / stored.storage_key
    if not path.is_file():
        raise NotFound("El archivo ya no está disponible.")
    return stored, path
