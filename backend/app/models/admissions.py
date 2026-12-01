"""Admissions: the record of a person registered as a new student by Admisiones.

The three photos are StoredFiles under the private storage root; they are only
served through the authorised admissions endpoints.
"""
from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .base import Timestamps, UUIDPrimaryKey, str_enum


class AdmissionApplication(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "admission_applications"
    __table_args__ = (UniqueConstraint("university_id", "document_number"),)

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True)
    period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="RESTRICT"), index=True)
    status: Mapped[str] = mapped_column(str_enum("admitido", name="admission_status"), default="admitido")
    given_names: Mapped[str] = mapped_column(String(120))
    first_surname: Mapped[str] = mapped_column(String(80))
    second_surname: Mapped[str | None] = mapped_column(String(80))
    document_type: Mapped[str] = mapped_column(String(2))
    document_number: Mapped[str] = mapped_column(String(20))
    phone: Mapped[str] = mapped_column(String(20))
    # Where the applicant can be reached; the institutional address is generated.
    contact_email: Mapped[str] = mapped_column(String(254))
    document_front_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="RESTRICT"))
    document_back_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="RESTRICT"))
    face_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stored_files.id", ondelete="RESTRICT"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id", ondelete="RESTRICT"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="RESTRICT"))
