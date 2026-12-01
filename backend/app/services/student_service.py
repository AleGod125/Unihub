"""Student directory, always filtered by the caller's scope."""
from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select

from ..auth.principal import Principal
from ..extensions import db
from ..models import Faculty, Profile, Program, Student, User


def list_students(principal: Principal, *, faculty_id: uuid.UUID | None, program_id: uuid.UUID | None,
                  status: str | None, query: str | None, page: int, per_page: int) -> dict:
    base = (
        select(Student, Profile, User, Program, Faculty)
        .join(Profile, Profile.id == Student.profile_id)
        .outerjoin(User, User.profile_id == Profile.id)
        .join(Program, Program.id == Student.program_id)
        .join(Faculty, Faculty.id == Program.faculty_id)
        .where(principal.scope.student_filter())
    )
    if faculty_id:
        base = base.where(Faculty.id == faculty_id)
    if program_id:
        base = base.where(Program.id == program_id)
    if status:
        base = base.where(Student.status == status)
    if query:
        like = f"%{query.strip().lower()}%"
        base = base.where(
            or_(
                func.lower(Profile.given_names + " " + Profile.first_surname + " " + func.coalesce(Profile.second_surname, "")).like(like),
                func.lower(Student.student_code).like(like),
                func.lower(User.email).like(like),
            )
        )
    total = db.session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.session.execute(
        base.order_by(Profile.first_surname, Profile.given_names).limit(per_page).offset((page - 1) * per_page)
    ).all()
    return {
        "total": total,
        "page": page,
        "perPage": per_page,
        "items": [
            {
                "id": str(student.id),
                "code": student.student_code,
                "name": profile.full_name,
                "email": user.email if user else None,
                "userId": str(user.id) if user else None,
                "level": student.current_level,
                "status": student.status,
                "program": {"id": str(program.id), "name": program.name},
                "faculty": {"id": str(faculty.id), "name": faculty.name},
            }
            for student, profile, user, program, faculty in rows
        ],
    }
