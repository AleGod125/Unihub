from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PROGRAM_LEVELS = {"tecnico", "tecnologo", "pregrado", "especializacion", "maestria", "doctorado"}
PROGRAM_MODALITIES = {"presencial", "virtual", "hibrida"}
PROGRAM_SHIFTS = {"diurna", "nocturna", "mixta"}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class IdentifyRequest(_Strict):
    email: str = Field(min_length=3, max_length=254)


class ActivateRequest(_Strict):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    activation_code: str | None = Field(default=None, alias="activationCode", max_length=20)


class LoginRequest(_Strict):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class FacultyCreate(_Strict):
    # No code: it is generated automatically from the name and kept unique.
    name: str = Field(min_length=3, max_length=160)


class FacultyUpdate(_Strict):
    name: str | None = Field(default=None, min_length=3, max_length=160)
    code: str | None = Field(default=None, min_length=2, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")
    is_active: bool | None = Field(default=None, alias="isActive")


class DeanAssignment(_Strict):
    professor_id: uuid.UUID = Field(alias="professorId")


class DirectorAssignment(_Strict):
    professor_id: uuid.UUID = Field(alias="professorId")


class ProfessorHire(_Strict):
    given_names: str = Field(alias="givenNames", min_length=2, max_length=120)
    first_surname: str = Field(alias="firstSurname", min_length=2, max_length=80)
    second_surname: str | None = Field(default=None, alias="secondSurname", max_length=80)
    document_type: str = Field(default="CC", alias="documentType", max_length=2)
    document_number: str = Field(alias="documentNumber", min_length=5, max_length=20)
    # decano and profesor need a faculty; a director needs the program they will lead.
    role: str = Field(default="profesor", max_length=10)
    faculty_id: uuid.UUID | None = Field(default=None, alias="facultyId")
    program_id: uuid.UUID | None = Field(default=None, alias="programId")
    employment: str = Field(default="planta", max_length=20)
    academic_degree: str = Field(alias="academicDegree", max_length=20)
    # Personal address to send the credentials to (optional).
    contact_email: str | None = Field(default=None, alias="contactEmail", max_length=254)


class CurriculumEntryCreate(_Strict):
    level: int = Field(ge=1, le=14)
    subject_id: uuid.UUID | None = Field(default=None, alias="subjectId")
    name: str | None = Field(default=None, min_length=3, max_length=160)
    credits: int | None = Field(default=None, ge=1, le=12)
    is_required: bool = Field(default=True, alias="isRequired")


class ProgramCreate(_Strict):
    # No facultyId (the program is created under a faculty's own route) and no
    # code (generated automatically from the name and kept unique).
    name: str = Field(min_length=3, max_length=160)
    level: str = Field(default="pregrado")
    modality: str = Field(default="presencial")
    shift: str = Field(default="diurna")
    duration_semesters: int = Field(alias="durationSemesters", ge=1, le=14)

    @field_validator("level")
    @classmethod
    def _valid_level(cls, value: str) -> str:
        if value not in PROGRAM_LEVELS:
            raise ValueError("Selecciona un nivel válido.")
        return value

    @field_validator("modality")
    @classmethod
    def _valid_modality(cls, value: str) -> str:
        if value not in PROGRAM_MODALITIES:
            raise ValueError("Selecciona una modalidad válida.")
        return value

    @field_validator("shift")
    @classmethod
    def _valid_shift(cls, value: str) -> str:
        if value not in PROGRAM_SHIFTS:
            raise ValueError("Selecciona una jornada válida.")
        return value


class TuitionUpdate(_Strict):
    # Whole pesos; a semester's tuition is never a fraction of one.
    amount: int = Field(ge=0, le=1_000_000_000)


# --- Academic offer (director) -------------------------------------------------------


class MeetingSlot(_Strict):
    weekday: int = Field(ge=1, le=7)
    starts_at: str = Field(alias="startsAt", pattern=r"^\d{2}:\d{2}$")
    ends_at: str = Field(alias="endsAt", pattern=r"^\d{2}:\d{2}$")
    room: str | None = Field(default=None, max_length=40)


SECTION_MODALITIES = {"presencial", "virtual", "hibrida"}


class SectionCreate(_Strict):
    program_id: uuid.UUID = Field(alias="programId")
    period: str = Field(min_length=3, max_length=10)
    subject_id: uuid.UUID = Field(alias="subjectId")
    capacity: int = Field(ge=1, le=500)
    professor_id: uuid.UUID | None = Field(default=None, alias="professorId")
    modality: str = Field(default="presencial")
    meetings: list[MeetingSlot] = Field(default_factory=list, max_length=10)

    @field_validator("modality")
    @classmethod
    def _valid_modality(cls, value: str) -> str:
        if value not in SECTION_MODALITIES:
            raise ValueError("Selecciona una modalidad válida.")
        return value


class SectionUpdate(_Strict):
    capacity: int | None = Field(default=None, ge=1, le=500)
    professor_id: uuid.UUID | None = Field(default=None, alias="professorId")
    modality: str | None = None
    meetings: list[MeetingSlot] | None = Field(default=None, max_length=10)

    @field_validator("modality")
    @classmethod
    def _valid_modality(cls, value: str | None) -> str | None:
        if value is not None and value not in SECTION_MODALITIES:
            raise ValueError("Selecciona una modalidad válida.")
        return value


class EnrollmentSelection(_Strict):
    section_ids: list[uuid.UUID] = Field(alias="sectionIds", max_length=15)


class PeriodCreate(_Strict):
    code: str = Field(pattern=r"^\d{4}-[12]$")


class PeriodUpdate(_Strict):
    enrollment_open: bool = Field(alias="enrollmentOpen")


# --- Teaching -----------------------------------------------------------------------------


class AssessmentIn(_Strict):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    weight: Decimal = Field(gt=0, le=100)
    due_on: date | None = Field(default=None, alias="dueOn")


class AssessmentPatch(_Strict):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    weight: Decimal | None = Field(default=None, gt=0, le=100)
    due_on: date | None = Field(default=None, alias="dueOn")


class GradeEntry(_Strict):
    enrollment_id: uuid.UUID = Field(alias="enrollmentId")
    score: Decimal | None = Field(default=None, ge=0, le=5)


class GradesIn(_Strict):
    grades: list[GradeEntry] = Field(max_length=500)
    reason: str | None = Field(default=None, max_length=200)


class SessionIn(_Strict):
    session_date: date = Field(alias="date")
    topic: str | None = Field(default=None, max_length=200)


ATTENDANCE_STATES = {"presente", "ausente", "tarde", "justificada"}


class AttendanceEntry(_Strict):
    enrollment_id: uuid.UUID = Field(alias="enrollmentId")
    status: str

    @field_validator("status")
    @classmethod
    def _valid_status(cls, value: str) -> str:
        if value not in ATTENDANCE_STATES:
            raise ValueError("Estado de asistencia no válido.")
        return value


class AttendanceIn(_Strict):
    records: list[AttendanceEntry] = Field(max_length=500)


class MeetingIn(_Strict):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    starts_at: datetime = Field(alias="startsAt")
    duration_minutes: int = Field(default=60, ge=5, le=600, alias="durationMinutes")
    mode: str = Field(default="enlace")
    location: str | None = Field(default=None, max_length=200)
    join_url: str | None = Field(default=None, max_length=500, alias="joinUrl")

    @field_validator("mode")
    @classmethod
    def _valid_mode(cls, value: str) -> str:
        if value not in {"presencial", "enlace", "integrada"}:
            raise ValueError("Selecciona un tipo de reunión válido.")
        return value


ACTIVITY_KINDS = {"tarea", "proyecto", "material"}


class ActivityIn(_Strict):
    kind: str = Field(default="tarea")
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    instructions: str | None = Field(default=None, max_length=10000)
    publish_at: datetime | None = Field(default=None, alias="publishAt")
    due_at: datetime | None = Field(default=None, alias="dueAt")
    max_score: Decimal | None = Field(default=None, gt=0, le=5, alias="maxScore")
    publish: bool = False
    accepts_files: bool = Field(default=True, alias="acceptsFiles")
    accepts_text: bool = Field(default=True, alias="acceptsText")
    # 1-3 = that corte; omitted = the course's General space.
    cut: int | None = Field(default=None, ge=1, le=3)

    @field_validator("kind")
    @classmethod
    def _valid_kind(cls, value: str) -> str:
        if value not in ACTIVITY_KINDS:
            raise ValueError("Selecciona un tipo de actividad válido.")
        return value


class ActivityPatch(_Strict):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    instructions: str | None = Field(default=None, max_length=10000)
    publish_at: datetime | None = Field(default=None, alias="publishAt")
    due_at: datetime | None = Field(default=None, alias="dueAt")
    max_score: Decimal | None = Field(default=None, gt=0, le=5, alias="maxScore")
    publish: bool = False
    accepts_files: bool | None = Field(default=None, alias="acceptsFiles")
    accepts_text: bool | None = Field(default=None, alias="acceptsText")
    cut: int | None = Field(default=None, ge=1, le=3)


class SubmissionReview(_Strict):
    score: Decimal | None = Field(default=None, ge=0, le=5)
    feedback: str | None = Field(default=None, max_length=5000)


# --- Ratings and communication ----------------------------------------------------------


class RatingIn(_Strict):
    professor_id: uuid.UUID = Field(alias="professorId")
    period_id: uuid.UUID = Field(alias="periodId")
    stars: int = Field(ge=1, le=5)


class ConversationStart(_Strict):
    user_id: uuid.UUID = Field(alias="userId")


class MessageIn(_Strict):
    body: str = Field(min_length=1, max_length=4000)


class NotificationsRead(_Strict):
    ids: list[uuid.UUID] | None = Field(default=None, max_length=200)


class AnnouncementIn(_Strict):
    title: str = Field(min_length=3, max_length=150)
    body: str = Field(min_length=3, max_length=4000)
    faculty_id: uuid.UUID | None = Field(default=None, alias="facultyId")
