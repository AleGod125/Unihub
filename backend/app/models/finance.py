"""Global finances, readable only by the rector.

TuitionFee: price of a program in a period. StudentCharge: what a student is
billed for a period (after scholarships). Payment: money received against a
charge. No payment gateway: payments are recorded, not processed.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .base import Timestamps, UUIDPrimaryKey, str_enum


class TuitionFee(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "tuition_fees"
    __table_args__ = (UniqueConstraint("program_id", "period_id"), CheckConstraint("amount >= 0", name="amount_positive"))

    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))


class StudentCharge(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "student_charges"
    __table_args__ = (
        UniqueConstraint("student_id", "period_id", "concept"),
        CheckConstraint("net_amount = gross_amount - discount_amount", name="net_is_gross_minus_discount"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    period_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("academic_periods.id", ondelete="CASCADE"), index=True)
    concept: Mapped[str] = mapped_column(String(40), default="matricula")
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    net_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    due_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(str_enum("pendiente", "parcial", "pagado", name="charge_status"), default="pendiente")


class Payment(UUIDPrimaryKey, Timestamps, db.Model):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),)

    charge_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("student_charges.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    paid_on: Mapped[date] = mapped_column(Date)
    method: Mapped[str] = mapped_column(
        str_enum("transferencia", "tarjeta", "efectivo", "credito_educativo", name="payment_method")
    )
