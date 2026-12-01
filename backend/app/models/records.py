"""Per-period student status: the basis for growth, retention and desertion.

Each row says what a student was in a period (level, status, results). Growth
compares active counts between periods; retention follows the students active
in one period into the next.
"""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .base import Timestamps, UUIDPrimaryKey, str_enum


class StudentPeriodRecord(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "student_period_records"
    __table_args__ = (UniqueConstraint("student_id", "period_id"),)

    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="CASCADE"), index=True)
    # Program at that moment (a student may transfer later).
    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True)
    semester_level: Mapped[int] = mapped_column(SmallInteger)
    # activo: studied this period · retirado: left during or before it (desertion)
    # graduado: finished the program at the end of the period · aplazado: approved leave
    status: Mapped[str] = mapped_column(
        str_enum("activo", "retirado", "graduado", "aplazado", name="period_status"), index=True
    )
    is_new: Mapped[bool] = mapped_column(default=False)
    period_gpa: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    credits_attempted: Mapped[int] = mapped_column(SmallInteger, default=0)
    credits_passed: Mapped[int] = mapped_column(SmallInteger, default=0)
