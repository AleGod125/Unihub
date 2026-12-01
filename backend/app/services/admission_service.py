"""Admissions: Admisiones registers a new student with their data and three photos.

Everything is one transaction (profile, institutional account, student, role,
stored photos, application row). The photo checks only look at format, size
and legibility of the file; this is NOT identity verification and does no OCR.
"""
from __future__ import annotations

import hashlib
import re
import struct
import uuid
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from werkzeug.datastructures import FileStorage

from flask import current_app

from ..auth.principal import Principal
from ..core.errors import ApiError, NotFound
from ..extensions import db
from ..models import (
    AcademicPeriod,
    AdmissionApplication,
    Program,
    Profile,
    RoleAssignment,
    Student,
    StoredFile,
    University,
    User,
)
from .auth_service import issue_activation_code
from .bulk_import_service import DOCUMENT_TYPES, _next_student_code
from .common import audit
from .coursework_service import _storage_root
from .institutional_email import create_user_with_institutional_email

MAX_IMAGE_BYTES = 6 * 1024 * 1024
# A face cropped from a 720p webcam is about 440×570, so the floor sits below that.
MIN_SHORT_SIDE = 360
FILE_KINDS = {"front": "document_front_file_id", "back": "document_back_file_id", "face": "face_file_id"}
_UPLOAD_FIELDS = {"documentFront": "front", "documentBack": "back", "face": "face"}
_LABELS = {"front": "La foto del frente del documento", "back": "La foto del reverso del documento", "face": "La foto del rostro"}
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
_DOC_NUMBER = re.compile(r"^[A-Za-z0-9]{4,20}$")


def _image_size(data: bytes) -> tuple[str, int, int] | None:
    """(content type, width, height) read from the file header, or None if it is not a JPEG/PNG/WebP."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        w, h = struct.unpack(">II", data[16:24])
        return "image/png", w, h
    if data[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xFF:
                i += 1 if marker == 0xFF else 2
                continue
            length = struct.unpack(">H", data[i + 2 : i + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                return "image/jpeg", w, h
            i += 2 + length
        return None
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        kind = data[12:16]
        if kind == b"VP8X":
            return "image/webp", 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
        if kind == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return "image/webp", (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if kind == b"VP8 ":
            w, h = struct.unpack("<HH", data[26:30])
            return "image/webp", w & 0x3FFF, h & 0x3FFF
    return None


def _store_image(principal: Principal, upload: FileStorage | None, kind: str, written: list[Path]) -> StoredFile:
    label = _LABELS[kind]
    if upload is None or not upload.filename:
        raise ApiError("missing_photo", f"{label} es obligatoria.", 422)
    data = upload.stream.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ApiError("file_too_large", f"{label} supera los 6 MB.", 413)
    info = _image_size(data)
    if not info:
        raise ApiError("invalid_image", f"{label} debe ser una imagen JPG, PNG o WebP válida.", 422)
    content_type, width, height = info
    if min(width, height) < MIN_SHORT_SIDE:
        raise ApiError("image_too_small", f"{label} es muy pequeña ({width}×{height}); necesita al menos {MIN_SHORT_SIDE} px por lado.", 422)
    key = f"{principal.user.university_id}/{uuid.uuid4().hex}"
    target = _storage_root() / key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    written.append(target)
    ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[content_type]
    stored = StoredFile(
        university_id=principal.user.university_id, uploaded_by=principal.user.id,
        original_name=f"{kind}.{ext}", content_type=content_type, size_bytes=len(data),
        storage_key=key, sha256=hashlib.sha256(data).hexdigest(),
    )
    db.session.add(stored)
    db.session.flush()
    return stored


def _period(university_id: uuid.UUID) -> AcademicPeriod:
    """The period being enrolled (open enrolment), else the current one."""
    period = db.session.scalar(
        select(AcademicPeriod)
        .where(AcademicPeriod.university_id == university_id, AcademicPeriod.enrollment_open.is_(True))
        .order_by(AcademicPeriod.starts_on)
        .limit(1)
    ) or db.session.scalar(
        select(AcademicPeriod).where(AcademicPeriod.university_id == university_id, AcademicPeriod.is_current.is_(True))
    )
    if not period:
        raise ApiError("no_period", "No hay un período académico para admitir estudiantes.", 409)
    return period


def options(principal: Principal) -> dict:
    uid = principal.user.university_id
    programs = db.session.execute(
        select(Program.id, Program.name, Program.level).join(Program.faculty).where(Program.faculty.has(university_id=uid)).order_by(Program.name)
    ).all()
    period = _period(uid)
    return {
        "period": {"id": str(period.id), "code": period.code},
        "programs": [{"id": str(i), "name": n, "level": lv} for i, n, lv in programs],
        "allowSkipPhotos": bool(current_app.config.get("ADMISSIONS_ALLOW_SKIP_PHOTOS")),
    }


def _clean(form, name: str, label: str, max_len: int, required: bool = True) -> str | None:
    value = " ".join((form.get(name) or "").split())
    if not value:
        if required:
            raise ApiError("missing_field", f"{label} es obligatorio.", 422, {"fields": {name: label}})
        return None
    if len(value) > max_len:
        raise ApiError("invalid_field", f"{label} es demasiado largo.", 422, {"fields": {name: label}})
    return value


def _serialize(app: AdmissionApplication, program: Program, period: AcademicPeriod, user: User, student: Student) -> dict:
    return {
        "id": str(app.id),
        "name": " ".join(p for p in (app.given_names, app.first_surname, app.second_surname) if p),
        "givenNames": app.given_names,
        "firstSurname": app.first_surname,
        "secondSurname": app.second_surname,
        "documentType": app.document_type,
        "documentNumber": app.document_number,
        "phone": app.phone,
        "contactEmail": app.contact_email,
        "program": {"id": str(program.id), "name": program.name},
        "period": {"id": str(period.id), "code": period.code},
        "institutionalEmail": user.email,
        "studentCode": student.student_code,
        "status": app.status,
        "photos": {kind: getattr(app, column) is not None for kind, column in FILE_KINDS.items()},
        "createdAt": app.created_at.isoformat(),
    }


def create(principal: Principal, form, files) -> dict:
    uid = principal.user.university_id
    university = db.session.get(University, uid)
    given = _clean(form, "givenNames", "Los nombres", 120)
    surname = _clean(form, "firstSurname", "El primer apellido", 80)
    second = _clean(form, "secondSurname", "El segundo apellido", 80, required=False)
    doc_type = (form.get("documentType") or "").strip().upper()
    if doc_type not in DOCUMENT_TYPES:
        raise ApiError("invalid_document_type", "Elige un tipo de documento válido.", 422, {"fields": {"documentType": "Tipo de documento"}})
    doc_number = (form.get("documentNumber") or "").replace(".", "").replace(" ", "")
    if not _DOC_NUMBER.match(doc_number):
        raise ApiError("invalid_document_number", "El número de documento debe tener entre 4 y 20 letras o números.", 422, {"fields": {"documentNumber": "Número de documento"}})
    phone = re.sub(r"[\s().-]", "", form.get("phone") or "")
    if not re.fullmatch(r"\+?\d{7,15}", phone):
        raise ApiError("invalid_phone", "Escribe un teléfono válido (7 a 15 dígitos).", 422, {"fields": {"phone": "Teléfono"}})
    contact_email = (form.get("contactEmail") or "").strip().lower()
    if not _EMAIL.match(contact_email) or len(contact_email) > 254:
        raise ApiError("invalid_email", "Escribe un correo electrónico válido.", 422, {"fields": {"contactEmail": "Correo electrónico"}})
    try:
        program_id = uuid.UUID(form.get("programId") or "")
    except ValueError as err:
        raise ApiError("missing_program", "Elige el programa al que ingresa.", 422, {"fields": {"programId": "Programa"}}) from err
    program = db.session.get(Program, program_id)
    if not program or program.faculty.university_id != uid:
        raise ApiError("missing_program", "Elige el programa al que ingresa.", 422, {"fields": {"programId": "Programa"}})
    if db.session.scalar(select(Profile.id).where(Profile.university_id == uid, Profile.document_number == doc_number)):
        raise ApiError("document_taken", "Ya existe una persona registrada con ese documento.", 409, {"fields": {"documentNumber": "Número de documento"}})

    period = _period(uid)
    skip = (form.get("skipPhotos") or "").lower() == "true"
    if skip and not current_app.config.get("ADMISSIONS_ALLOW_SKIP_PHOTOS"):
        raise ApiError("photos_required", "Las fotos son obligatorias.", 422)
    written: list[Path] = []
    try:
        # With the demo switch on, a photo that was not sent is simply left empty.
        stored = {
            kind: _store_image(principal, files.get(field), kind, written) if not skip or files.get(field) else None
            for field, kind in _UPLOAD_FIELDS.items()
        }
        profile = Profile(university_id=uid, given_names=given, first_surname=surname, second_surname=second,
                          document_type=doc_type, document_number=doc_number)
        db.session.add(profile)
        db.session.flush()
        user = create_user_with_institutional_email(university, profile.id, given, surname, second)
        student = Student(
            university_id=uid, profile_id=profile.id, program_id=program.id, entry_period_id=period.id, current_level=1,
            student_code=_next_student_code(uid, f"{period.code}{program.code}"), status="activo",
        )
        db.session.add(student)
        db.session.add(RoleAssignment(user_id=user.id, role="estudiante", university_id=uid, starts_on=period.starts_on))
        db.session.flush()
        code = issue_activation_code(user)
        application = AdmissionApplication(
            university_id=uid, program_id=program.id, period_id=period.id, given_names=given, first_surname=surname,
            second_surname=second, document_type=doc_type, document_number=doc_number, phone=phone,
            contact_email=contact_email,
            document_front_file_id=stored["front"] and stored["front"].id, document_back_file_id=stored["back"] and stored["back"].id,
            face_file_id=stored["face"] and stored["face"].id, created_by=principal.user.id, profile_id=profile.id, user_id=user.id, student_id=student.id,
        )
        db.session.add(application)
        db.session.flush()
        audit(principal, "admission.created", "student", student.id,
              {"program": program.name, "period": period.code, "photosSkipped": [k for k, v in stored.items() if v is None]})
    except IntegrityError as err:
        db.session.rollback()
        for path in written:
            path.unlink(missing_ok=True)
        raise ApiError("document_taken", "Ya existe una persona registrada con ese documento.", 409) from err
    except Exception:
        db.session.rollback()
        for path in written:
            path.unlink(missing_ok=True)
        raise
    return {**_serialize(application, program, period, user, student), "activationCode": code}


def _row_query():
    return (
        select(AdmissionApplication, Program, AcademicPeriod, User, Student)
        .join(Program, Program.id == AdmissionApplication.program_id)
        .join(AcademicPeriod, AcademicPeriod.id == AdmissionApplication.period_id)
        .join(User, User.id == AdmissionApplication.user_id)
        .join(Student, Student.id == AdmissionApplication.student_id)
    )


def listing(principal: Principal, *, query: str | None, period: str | None, page: int, per_page: int) -> dict:
    uid = principal.user.university_id
    base = _row_query().where(AdmissionApplication.university_id == uid)
    if period:
        base = base.where(AcademicPeriod.code == period)
    if query:
        like = f"%{query.strip()}%"
        base = base.where(or_(
            AdmissionApplication.given_names.ilike(like), AdmissionApplication.first_surname.ilike(like),
            AdmissionApplication.document_number.ilike(like), User.email.ilike(like),
        ))
    total = db.session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.session.execute(base.order_by(AdmissionApplication.created_at.desc()).limit(per_page).offset((page - 1) * per_page)).all()
    today = db.session.scalar(
        select(func.count()).select_from(AdmissionApplication).where(
            AdmissionApplication.university_id == uid, func.date(AdmissionApplication.created_at) == func.current_date()
        )
    ) or 0
    period_row = _period(uid)
    in_period = db.session.scalar(
        select(func.count()).select_from(AdmissionApplication).where(AdmissionApplication.period_id == period_row.id)
    ) or 0
    return {
        "total": total, "today": today, "periodCode": period_row.code, "periodTotal": in_period,
        "page": page, "perPage": per_page, "items": [_serialize(*r) for r in rows],
    }


def get(principal: Principal, application_id: uuid.UUID) -> dict:
    row = db.session.execute(
        _row_query().where(AdmissionApplication.id == application_id, AdmissionApplication.university_id == principal.user.university_id)
    ).first()
    if not row:
        raise NotFound("No existe esa admisión.")
    return _serialize(*row)


def photo(principal: Principal, application_id: uuid.UUID, kind: str) -> tuple[StoredFile, Path]:
    column = FILE_KINDS.get(kind)
    application = db.session.get(AdmissionApplication, application_id)
    if not column or not application or application.university_id != principal.user.university_id:
        raise NotFound("No existe esa foto.")
    file_id = getattr(application, column)
    stored = db.session.get(StoredFile, file_id) if file_id else None
    if not stored:
        raise NotFound("Esa foto se omitió en la admisión.")
    path = _storage_root() / stored.storage_key
    if not path.is_file():
        raise NotFound("La foto ya no está disponible.")
    return stored, path
