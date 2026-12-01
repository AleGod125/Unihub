"""The institution tree: University → Faculty → Program, plus academic periods."""
from __future__ import annotations

import uuid
from datetime import date

from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Index, Integer, Numeric, SmallInteger, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .base import Timestamps, UUIDPrimaryKey, str_enum


class University(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "universities"

    name: Mapped[str] = mapped_column(String(200))
    short_name: Mapped[str] = mapped_column(String(40))
    # Only addresses under this domain can sign in (e.g. "cul.edu.co").
    email_domain: Mapped[str] = mapped_column(String(120), unique=True)
    city: Mapped[str | None] = mapped_column(String(120))

    # Academic rules the institution configures; nothing below is a universal truth.
    passing_grade: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("3.00"), server_default=text("3.00"))
    # Early-warning thresholds: they prioritise follow-up, they never decide anything.
    alert_attendance_below: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("80"), server_default=text("80"))
    alert_failing_subjects: Mapped[int] = mapped_column(SmallInteger, default=2, server_default=text("2"))
    alert_missing_submissions: Mapped[int] = mapped_column(SmallInteger, default=3, server_default=text("3"))
    alert_grade_drop: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0.50"), server_default=text("0.50"))
    # Below this many responses a professor's rating is not shown (anonymity and noise).
    rating_min_responses: Mapped[int] = mapped_column(SmallInteger, default=5, server_default=text("5"))
    max_upload_mb: Mapped[int] = mapped_column(SmallInteger, default=20, server_default=text("20"))

    faculties: Mapped[list[Faculty]] = relationship(back_populates="university", order_by="Faculty.name")
    periods: Mapped[list[AcademicPeriod]] = relationship(back_populates="university", order_by="AcademicPeriod.starts_on")


class AcademicPeriod(UUIDPrimaryKey, Timestamps, db.Model):
    """A semester, e.g. 2026-2. Every time-based metric is computed per period."""

    __tablename__ = "academic_periods"
    __table_args__ = (
        UniqueConstraint("university_id", "code"),
        # At most one current period per university.
        Index("uq_academic_periods_current", "university_id", unique=True, postgresql_where=text("is_current")),
    )

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(10))
    year: Mapped[int] = mapped_column(SmallInteger)
    term: Mapped[int] = mapped_column(SmallInteger)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    # Students may build and confirm their schedule for this period only while open.
    enrollment_open: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    university: Mapped[University] = relationship(back_populates="periods")


class Faculty(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "faculties"
    __table_args__ = (UniqueConstraint("university_id", "name"), UniqueConstraint("university_id", "code"))

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    code: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    university: Mapped[University] = relationship(back_populates="faculties")
    programs: Mapped[list[Program]] = relationship(back_populates="faculty", order_by="Program.name")


class Program(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "programs"
    __table_args__ = (
        # The same program name may exist twice in one faculty if it runs in a
        # different jornada (e.g. Arquitectura diurna and Arquitectura nocturna).
        UniqueConstraint("faculty_id", "name", "shift"),
        UniqueConstraint("faculty_id", "code"),
    )

    faculty_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("faculties.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    code: Mapped[str] = mapped_column(String(20))
    level: Mapped[str] = mapped_column(
        str_enum("tecnico", "tecnologo", "pregrado", "especializacion", "maestria", "doctorado", name="program_level"),
        default="pregrado",
    )
    modality: Mapped[str] = mapped_column(str_enum("presencial", "virtual", "hibrida", name="program_modality"), default="presencial")
    shift: Mapped[str] = mapped_column(str_enum("diurna", "nocturna", "mixta", name="program_shift"), default="diurna")
    duration_semesters: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    faculty: Mapped[Faculty] = relationship(back_populates="programs")
