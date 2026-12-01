"""Academic period lookups."""
from __future__ import annotations

import uuid

from sqlalchemy import select

from ..core.errors import NotFound
from ..extensions import db
from ..models import AcademicPeriod


def list_periods(university_id: uuid.UUID) -> list[AcademicPeriod]:
    return list(
        db.session.scalars(
            select(AcademicPeriod).where(AcademicPeriod.university_id == university_id).order_by(AcademicPeriod.starts_on)
        )
    )


def resolve_period(university_id: uuid.UUID, code: str | None) -> AcademicPeriod:
    """The requested period, or the current one."""
    stmt = select(AcademicPeriod).where(AcademicPeriod.university_id == university_id)
    stmt = stmt.where(AcademicPeriod.code == code) if code else stmt.where(AcademicPeriod.is_current.is_(True))
    period = db.session.scalar(stmt)
    if not period:
        raise NotFound("No existe ese período académico.")
    return period


def previous_period(period: AcademicPeriod) -> AcademicPeriod | None:
    return db.session.scalar(
        select(AcademicPeriod)
        .where(AcademicPeriod.university_id == period.university_id, AcademicPeriod.starts_on < period.starts_on)
        .order_by(AcademicPeriod.starts_on.desc())
        .limit(1)
    )


def periods_until(period: AcademicPeriod, limit: int = 6) -> list[AcademicPeriod]:
    rows = db.session.scalars(
        select(AcademicPeriod)
        .where(AcademicPeriod.university_id == period.university_id, AcademicPeriod.starts_on <= period.starts_on)
        .order_by(AcademicPeriod.starts_on.desc())
        .limit(limit)
    )
    return list(reversed(list(rows)))


# Colombian semesters: the first runs February to June, the second August to December.
TERM_DATES = {1: ((2, 1), (6, 1)), 2: ((8, 1), (12, 1))}


def make_period(university_id: uuid.UUID, year: int, term: int, *, is_current: bool) -> AcademicPeriod:
    from datetime import date

    (start_month, start_day), (end_month, end_day) = TERM_DATES[term]
    return AcademicPeriod(
        university_id=university_id,
        code=f"{year}-{term}",
        year=year,
        term=term,
        starts_on=date(year, start_month, start_day),
        ends_on=date(year, end_month, end_day),
        is_current=is_current,
    )


def create_period(university_id: uuid.UUID, code: str) -> AcademicPeriod:
    from ..core.errors import ApiError

    year, term = (int(part) for part in code.split("-", 1))
    if db.session.scalar(select(AcademicPeriod).where(AcademicPeriod.university_id == university_id, AcademicPeriod.code == code)):
        raise ApiError("duplicate_period", f"Ya existe el período {code}.", 409)
    period = make_period(university_id, year, term, is_current=False)
    db.session.add(period)
    db.session.flush()
    return period


def set_enrollment_open(university_id: uuid.UUID, code: str, is_open: bool) -> AcademicPeriod:
    """Only one period accepts enrolments at a time, and never one that already ended."""
    from datetime import date

    from ..core.errors import ApiError

    period = resolve_period(university_id, code)
    if is_open:
        if period.ends_on < date.today():
            raise ApiError("period_closed", f"El período {period.code} ya terminó.", 409)
        for other in db.session.scalars(
            select(AcademicPeriod).where(AcademicPeriod.university_id == university_id, AcademicPeriod.enrollment_open.is_(True))
        ):
            other.enrollment_open = False
    period.enrollment_open = is_open
    db.session.flush()
    return period
