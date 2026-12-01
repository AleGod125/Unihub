"""Global finances: billing, collection and outstanding balance (rector only)."""
from __future__ import annotations

from decimal import Decimal

import uuid

from sqlalchemy import func, select

from ..auth.principal import Principal
from ..auth.scope import Scope
from ..core.errors import NotFound
from ..extensions import db
from ..models import AcademicPeriod, Faculty, Payment, Profile, Program, Student, StudentCharge, StudentPeriodRecord, TuitionFee
from . import metrics_service as metrics
from .periods import periods_until, previous_period


def _paid_per_charge():
    return (
        select(Payment.charge_id, func.sum(Payment.amount).label("paid"))
        .group_by(Payment.charge_id)
        .subquery()
    )


def _totals(period: AcademicPeriod, group_by=None, scope: Scope | None = None):
    paid = _paid_per_charge()
    columns = [
        func.coalesce(func.sum(StudentCharge.gross_amount), 0).label("gross"),
        func.coalesce(func.sum(StudentCharge.discount_amount), 0).label("discounts"),
        func.coalesce(func.sum(StudentCharge.net_amount), 0).label("billed"),
        func.coalesce(func.sum(paid.c.paid), 0).label("collected"),
        func.count(StudentCharge.id).label("charges"),
        func.count(func.distinct(StudentCharge.student_id)).label("students"),
    ]
    stmt = (
        select(*(group_by or []), *columns)
        .select_from(StudentCharge)
        # Attributed to the program the student was in during that period.
        .join(
            StudentPeriodRecord,
            (StudentPeriodRecord.student_id == StudentCharge.student_id)
            & (StudentPeriodRecord.period_id == StudentCharge.period_id),
        )
        .join(Program, Program.id == StudentPeriodRecord.program_id)
        .join(Faculty, Faculty.id == Program.faculty_id)
        .outerjoin(paid, paid.c.charge_id == StudentCharge.id)
        .where(StudentCharge.period_id == period.id, Faculty.university_id == period.university_id)
    )
    if scope is not None:
        stmt = stmt.where(scope.program_filter())
    if group_by:
        stmt = stmt.group_by(*group_by)
    return stmt


def _money(value) -> int:
    return int(Decimal(value or 0).quantize(Decimal("1")))


def _shape(row) -> dict:
    billed, collected = _money(row.billed), _money(row.collected)
    return {
        "gross": _money(row.gross),
        "discounts": _money(row.discounts),
        "billed": billed,
        "collected": collected,
        "outstanding": billed - collected,
        "collectionRate": round(collected / billed * 100, 1) if billed else None,
        "charges": row.charges,
        "students": row.students,
    }


def overview(principal: Principal, period: AcademicPeriod) -> dict:
    """Billing for the caller's scope: the whole university for the rector, one faculty or program for the rest."""
    scope = principal.scope
    prev = previous_period(period)
    now = _shape(db.session.execute(_totals(period, scope=scope)).one())
    before = _shape(db.session.execute(_totals(prev, scope=scope)).one()) if prev else None

    by_faculty = [
        {"id": str(r.id), "name": r.name, **_shape(r)}
        for r in db.session.execute(_totals(period, [Faculty.id, Faculty.name], scope).order_by(Faculty.name))
    ]
    by_program = [
        {"id": str(r.id), "name": r.name, "faculty": r.faculty, **_shape(r)}
        for r in db.session.execute(
            _totals(period, [Program.id, Program.name, Faculty.name.label("faculty")], scope).order_by(Faculty.name, Program.name)
        )
    ]
    tuition = {
        str(program_id): _money(amount)
        for program_id, amount in db.session.execute(
            select(TuitionFee.program_id, TuitionFee.amount).where(TuitionFee.period_id == period.id)
        )
    }
    for row in by_program:
        row["tuition"] = tuition.get(row["id"])

    evolution = []
    for p in periods_until(period):
        s = _shape(db.session.execute(_totals(p, scope=scope)).one())
        evolution.append({"period": p.code, "billed": s["billed"], "collected": s["collected"], "collectionRate": s["collectionRate"]})

    def compare(key: str) -> dict:
        return metrics.compare_count(now[key], before[key] if before else None)

    return {
        "period": period.code,
        "previousPeriod": prev.code if prev else None,
        "currency": "COP",
        "billed": compare("billed"),
        "collected": compare("collected"),
        "outstanding": compare("outstanding"),
        "discounts": compare("discounts"),
        "collectionRate": {
            "value": now["collectionRate"],
            "previous": before["collectionRate"] if before else None,
            "change": round(now["collectionRate"] - before["collectionRate"], 1)
            if before and now["collectionRate"] is not None and before["collectionRate"] is not None
            else None,
            "changeKind": "points",
        },
        "studentsBilled": now["students"],
        "byFaculty": by_faculty,
        "byProgram": by_program,
        "evolution": evolution,
    }


def list_charges(principal: Principal, period: AcademicPeriod, *, faculty_id: uuid.UUID | None,
                 program_id: uuid.UUID | None, status: str | None, query: str | None, page: int, per_page: int) -> dict:
    """One row per matrícula charged this period, with its payment status: pagada, parcial o pendiente."""
    paid = _paid_per_charge()
    base = (
        select(StudentCharge, Student, Profile, Program, Faculty, paid.c.paid)
        .join(Student, Student.id == StudentCharge.student_id)
        .join(Profile, Profile.id == Student.profile_id)
        .join(
            StudentPeriodRecord,
            (StudentPeriodRecord.student_id == StudentCharge.student_id) & (StudentPeriodRecord.period_id == StudentCharge.period_id),
        )
        .join(Program, Program.id == StudentPeriodRecord.program_id)
        .join(Faculty, Faculty.id == Program.faculty_id)
        .outerjoin(paid, paid.c.charge_id == StudentCharge.id)
        .where(StudentCharge.period_id == period.id, Faculty.university_id == period.university_id, principal.scope.program_filter())
    )
    if faculty_id:
        base = base.where(Faculty.id == faculty_id)
    if program_id:
        base = base.where(Program.id == program_id)
    if status:
        base = base.where(StudentCharge.status == status)
    if query:
        like = f"%{query.strip().lower()}%"
        base = base.where(
            func.lower(Profile.given_names + " " + Profile.first_surname + " " + func.coalesce(Profile.second_surname, "")).like(like)
            | func.lower(Student.student_code).like(like)
        )
    total = db.session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.session.execute(
        base.order_by(StudentCharge.due_on, Profile.first_surname).limit(per_page).offset((page - 1) * per_page)
    ).all()
    return {
        "total": total,
        "page": page,
        "perPage": per_page,
        "items": [
            {
                "id": str(charge.id),
                "studentId": str(student.id),
                "studentName": profile.full_name,
                "studentCode": student.student_code,
                "program": {"id": str(program.id), "name": program.name},
                "faculty": {"id": str(faculty.id), "name": faculty.name},
                "concept": charge.concept,
                "grossAmount": _money(charge.gross_amount),
                "discountAmount": _money(charge.discount_amount),
                "netAmount": _money(charge.net_amount),
                "paidAmount": _money(paid_amount),
                "dueOn": charge.due_on.isoformat(),
                "status": charge.status,
            }
            for charge, student, profile, program, faculty, paid_amount in rows
        ],
    }


def _owned_program(university_id: uuid.UUID, program_id: uuid.UUID) -> Program:
    program = db.session.get(Program, program_id)
    if not program or program.faculty.university_id != university_id:
        raise NotFound("No existe ese programa.")
    return program


def get_tuition(university_id: uuid.UUID, program_id: uuid.UUID, period: AcademicPeriod) -> int | None:
    _owned_program(university_id, program_id)
    amount = db.session.scalar(
        select(TuitionFee.amount).where(TuitionFee.program_id == program_id, TuitionFee.period_id == period.id)
    )
    return _money(amount) if amount is not None else None


def set_tuition(university_id: uuid.UUID, program_id: uuid.UUID, period: AcademicPeriod, amount: int) -> int:
    """Sets (or creates) the semester's tuition for a program. One row per program+period."""
    _owned_program(university_id, program_id)
    row = db.session.scalar(
        select(TuitionFee).where(TuitionFee.program_id == program_id, TuitionFee.period_id == period.id)
    )
    if row:
        row.amount = amount
    else:
        row = TuitionFee(program_id=program_id, period_id=period.id, amount=amount)
        db.session.add(row)
    db.session.flush()
    return _money(row.amount)
