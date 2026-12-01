"""Anonymous ratings of professors by their students.

The rating row never references the student. A separate receipt records that
a student already rated a professor for a period (to block duplicates and
check eligibility), and the two are written in one transaction with nothing
linking them: no student id, no timestamp on the rating.
"""
from __future__ import annotations

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .base import UUIDPrimaryKey


class ProfessorRating(UUIDPrimaryKey, db.Model):
    __tablename__ = "professor_ratings"
    __table_args__ = (CheckConstraint("stars BETWEEN 1 AND 5", name="stars_range"),)

    professor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("professors.id", ondelete="CASCADE"), index=True)
    period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="CASCADE"), index=True)
    stars: Mapped[int] = mapped_column(SmallInteger)


class RatingReceipt(UUIDPrimaryKey, db.Model):
    __tablename__ = "rating_receipts"
    __table_args__ = (UniqueConstraint("student_id", "professor_id", "period_id"),)

    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    professor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("professors.id", ondelete="CASCADE"))
    period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="CASCADE"))
