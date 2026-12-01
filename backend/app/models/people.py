"""People and accounts.

A Profile is a person. A User is their UniHub account (institutional email).
RoleAssignment says what a user is and over which part of the institution:
Rector → university, Decano → faculty, Director → program, Profesor and
Estudiante → their own records. Assignments keep history (starts_on/ends_on)
so performance can be attributed to whoever held the role in a period.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .base import Timestamps, UUIDPrimaryKey, str_enum

ROLES = ("rector", "decano", "director", "profesor", "estudiante", "admisiones", "admin")


class Profile(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "profiles"
    __table_args__ = (UniqueConstraint("university_id", "document_number"),)

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    given_names: Mapped[str] = mapped_column(String(120))
    first_surname: Mapped[str] = mapped_column(String(80))
    second_surname: Mapped[str | None] = mapped_column(String(80))
    document_type: Mapped[str] = mapped_column(str_enum("CC", "TI", "CE", "PA", name="document_type"), default="CC")
    document_number: Mapped[str] = mapped_column(String(20))
    birth_date: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(str_enum("F", "M", "X", name="gender"))
    # Synthetic rows are flagged so they can be removed before real data arrives.
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    user: Mapped[User | None] = relationship(back_populates="profile", uselist=False)
    student: Mapped[Student | None] = relationship(back_populates="profile", uselist=False)
    professor: Mapped[Professor | None] = relationship(back_populates="profile", uselist=False)

    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.given_names, self.first_surname, self.second_surname) if p)


class User(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "users"

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), unique=True)
    # Always lowercase; unique across UniHub.
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(str_enum("pending", "active", "disabled", name="user_status"), default="pending")
    activation_code_hash: Mapped[str | None] = mapped_column(String(255))
    activation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    profile: Mapped[Profile] = relationship(back_populates="user")
    roles: Mapped[list[RoleAssignment]] = relationship(back_populates="user", cascade="all, delete-orphan")


class RoleAssignment(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "role_assignments"
    __table_args__ = (
        # Each role carries exactly the scope it needs.
        CheckConstraint(
            "(role IN ('rector', 'admisiones', 'admin') AND faculty_id IS NULL AND program_id IS NULL)"
            " OR (role = 'decano' AND faculty_id IS NOT NULL AND program_id IS NULL)"
            " OR (role = 'director' AND program_id IS NOT NULL)"
            " OR (role IN ('profesor', 'estudiante'))",
            name="scope_matches_role",
        ),
        # One current dean per faculty and one current director per program.
        Index(
            "uq_role_assignments_current_dean",
            "faculty_id",
            unique=True,
            postgresql_where=text("role = 'decano' AND ends_on IS NULL"),
        ),
        Index(
            "uq_role_assignments_current_director",
            "program_id",
            unique=True,
            postgresql_where=text("role = 'director' AND ends_on IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(str_enum(*ROLES, name="role"))
    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    faculty_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("faculties.id", ondelete="CASCADE"), index=True)
    program_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)

    user: Mapped[User] = relationship(back_populates="roles")

    @property
    def is_current(self) -> bool:
        return self.ends_on is None


class Student(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("university_id", "student_code"),)

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), unique=True)
    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True)
    student_code: Mapped[str] = mapped_column(String(20))
    entry_period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="RESTRICT"))
    current_level: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(
        str_enum("activo", "retirado", "graduado", "aplazado", name="student_status"), default="activo", index=True
    )

    profile: Mapped[Profile] = relationship(back_populates="student")
    program: Mapped["Program"] = relationship()


class Professor(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "professors"

    university_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), unique=True)
    faculty_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("faculties.id", ondelete="RESTRICT"), index=True)
    employment: Mapped[str] = mapped_column(str_enum("planta", "catedra", name="employment_type"), default="planta")
    academic_degree: Mapped[str] = mapped_column(
        str_enum("pregrado", "especializacion", "maestria", "doctorado", name="academic_degree")
    )
    hired_on: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    profile: Mapped[Profile] = relationship(back_populates="professor")
