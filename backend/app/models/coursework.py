"""Coursework: activities a professor publishes, what students hand in, and files.

Files never live in a public folder: StoredFile only records where the bytes
are on the server, and every download goes through an authorised endpoint.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Numeric, SmallInteger, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .base import Timestamps, UUIDPrimaryKey, str_enum


class StoredFile(UUIDPrimaryKey, db.Model):
    __tablename__ = "stored_files"

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    # Opaque path under the private storage root; never derived from user input.
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)
    sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))


class Activity(UUIDPrimaryKey, Timestamps, db.Model):
    """A task, project or published material for one group."""

    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint("max_score IS NULL OR (max_score > 0 AND max_score <= 5)", name="max_score_range"),
        CheckConstraint("cut IS NULL OR cut BETWEEN 1 AND 3", name="cut_range"),
    )

    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_sections.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Grading period the activity belongs to (1, 2 or 3); NULL = the course's "General" space.
    cut: Mapped[int | None] = mapped_column(SmallInteger)
    kind: Mapped[str] = mapped_column(str_enum("tarea", "proyecto", "material", name="activity_kind"), default="tarea")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    instructions: Mapped[str | None] = mapped_column(Text)
    # Visible to students from this moment (and only once published).
    publish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    status: Mapped[str] = mapped_column(str_enum("borrador", "publicada", name="activity_status"), default="borrador")
    accepts_files: Mapped[bool] = mapped_column(Boolean, default=True)
    accepts_text: Mapped[bool] = mapped_column(Boolean, default=True)

    files: Mapped[list[StoredFile]] = relationship(secondary="activity_files")


class ActivityFile(db.Model):
    __tablename__ = "activity_files"

    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"), primary_key=True)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_files.id", ondelete="CASCADE"), primary_key=True)


class Submission(UUIDPrimaryKey, Timestamps, db.Model):
    """What one enrolled student handed in for an activity (resubmitting replaces it)."""

    __tablename__ = "submissions"
    __table_args__ = (
        UniqueConstraint("activity_id", "enrollment_id"),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 5", name="score_range"),
    )

    activity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("activities.id", ondelete="CASCADE"), index=True)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("enrollments.id", ondelete="CASCADE"), index=True)
    text_answer: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(str_enum("entregada", "revisada", name="submission_status"), default="entregada")
    score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    feedback: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    files: Mapped[list[StoredFile]] = relationship(secondary="submission_files")


class SubmissionFile(db.Model):
    __tablename__ = "submission_files"

    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"), primary_key=True)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_files.id", ondelete="CASCADE"), primary_key=True)


class Meeting(UUIDPrimaryKey, Timestamps, db.Model):
    """A class meeting or video call scheduled for a group.

    mode: presencial (a place), enlace (a link the professor provides) or
    integrada (UniHub's own video room at /sala/<id>; see services/room_hub.py).
    """

    __tablename__ = "meetings"
    __table_args__ = (CheckConstraint("duration_minutes BETWEEN 5 AND 600", name="duration_range"),)

    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_sections.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    duration_minutes: Mapped[int] = mapped_column(default=60)
    mode: Mapped[str] = mapped_column(str_enum("presencial", "enlace", "integrada", name="meeting_mode"), default="enlace")
    location: Mapped[str | None] = mapped_column(String(200))
    join_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(str_enum("programada", "cancelada", name="meeting_status"), default="programada")
    # Unguessable secret of the guest invitation link (None = no active link); lets people without a UniHub account in.
    guest_token: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
