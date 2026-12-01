"""Curriculum (pénsum) and teaching.

Program → program_curriculum → Subject defines the pénsum.
Subject + AcademicPeriod → CourseSection (a group, taught by a Professor).
Student → Enrollment → CourseSection; Assessments, Grades and Attendance hang
from the section and the enrollment.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .base import Timestamps, UUIDPrimaryKey, str_enum


class Subject(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("university_id", "code"), CheckConstraint("credits > 0", name="credits_positive"))

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    # Faculty that owns and staffs the subject.
    faculty_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("faculties.id", ondelete="RESTRICT"), index=True)
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(160))
    credits: Mapped[int] = mapped_column(SmallInteger)


class ProgramCurriculum(UUIDPrimaryKey, Timestamps, db.Model):
    """One subject inside a program's pénsum, at a given semester level."""

    __tablename__ = "program_curriculum"
    __table_args__ = (
        UniqueConstraint("program_id", "subject_id"),
        CheckConstraint("semester_level BETWEEN 1 AND 14", name="level_range"),
    )

    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subjects.id", ondelete="RESTRICT"), index=True)
    semester_level: Mapped[int] = mapped_column(SmallInteger)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)

    subject: Mapped[Subject] = relationship()


class CourseSection(UUIDPrimaryKey, Timestamps, db.Model):
    """A group of a subject in a period, e.g. Cálculo I, grupo A, 2026-2."""

    __tablename__ = "course_sections"
    __table_args__ = (UniqueConstraint("subject_id", "period_id", "program_id", "group_code"),)

    subject_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subjects.id", ondelete="RESTRICT"), index=True)
    period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="RESTRICT"), index=True)
    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True)
    professor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("professors.id", ondelete="SET NULL"), index=True)
    group_code: Mapped[str] = mapped_column(String(10))
    capacity: Mapped[int] = mapped_column(SmallInteger, default=40)
    # borrador: the director is still shaping it · publicado: offered for enrollment
    # cerrado: no longer accepts enrollments. Historical groups are published.
    status: Mapped[str] = mapped_column(
        str_enum("borrador", "publicado", "cerrado", name="section_status"), default="borrador", server_default="publicado"
    )
    modality: Mapped[str] = mapped_column(
        str_enum("presencial", "virtual", "hibrida", name="section_modality"), default="presencial", server_default="presencial"
    )

    subject: Mapped[Subject] = relationship()
    meetings: Mapped[list["SectionMeeting"]] = relationship(
        back_populates="section", cascade="all, delete-orphan", order_by=lambda: [SectionMeeting.weekday, SectionMeeting.starts_at]
    )


class SectionMeeting(UUIDPrimaryKey, Timestamps, db.Model):
    """One weekly time slot of a group: the timetable students combine at enrollment."""

    __tablename__ = "section_meetings"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 1 AND 7", name="weekday_range"),
        CheckConstraint("ends_at > starts_at", name="ends_after_start"),
    )

    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_sections.id", ondelete="CASCADE"), index=True)
    # ISO weekday: 1 = lunes … 7 = domingo.
    weekday: Mapped[int] = mapped_column(SmallInteger)
    starts_at: Mapped[time] = mapped_column(Time)
    ends_at: Mapped[time] = mapped_column(Time)
    # Physical room, when the group meets in one.
    room: Mapped[str | None] = mapped_column(String(40))

    section: Mapped[CourseSection] = relationship(back_populates="meetings")


class ClassSession(UUIDPrimaryKey, Timestamps, db.Model):
    """One class held on a date: attendance belongs to it."""

    __tablename__ = "class_sessions"
    __table_args__ = (UniqueConstraint("section_id", "session_date"),)

    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_sections.id", ondelete="CASCADE"), index=True)
    session_date: Mapped[date] = mapped_column(Date)
    topic: Mapped[str | None] = mapped_column(String(200))


class Enrollment(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("section_id", "student_id"),
        CheckConstraint("final_grade IS NULL OR final_grade BETWEEN 0 AND 5", name="final_grade_range"),
    )

    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_sections.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(str_enum("inscrito", "cancelado", name="enrollment_status"), default="inscrito")
    # Filled when the period closes. Scale 0.0–5.0, passing grade 3.0.
    final_grade: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    passed: Mapped[bool | None] = mapped_column(Boolean)


class Assessment(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "assessments"
    __table_args__ = (CheckConstraint("weight > 0 AND weight <= 100", name="weight_range"),)

    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_sections.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    # Percentage of the final grade.
    weight: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    due_on: Mapped[date | None] = mapped_column(Date)
    # Students only see scores once the professor publishes them.
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("true"))


class Grade(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "grades"
    __table_args__ = (
        UniqueConstraint("assessment_id", "enrollment_id"),
        CheckConstraint("score BETWEEN 0 AND 5", name="score_range"),
    )

    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("enrollments.id", ondelete="CASCADE"), index=True)
    score: Mapped[Decimal] = mapped_column(Numeric(3, 2))


class GradeChange(UUIDPrimaryKey, db.Model):
    """Audit trail of every score written after the first one."""

    __tablename__ = "grade_changes"

    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("enrollments.id", ondelete="CASCADE"), index=True)
    old_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    new_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    reason: Mapped[str | None] = mapped_column(String(200))


class Attendance(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("enrollment_id", "session_date"),)

    section_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("course_sections.id", ondelete="CASCADE"), index=True)
    # section_id and session_date stay denormalised: Rectoría's metrics read them directly.
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("class_sessions.id", ondelete="CASCADE"), index=True)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("enrollments.id", ondelete="CASCADE"), index=True)
    session_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(
        str_enum("presente", "ausente", "tarde", "justificada", name="attendance_status")
    )
