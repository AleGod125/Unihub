from datetime import date

from sqlalchemy import func, select

from app.extensions import db
from app.models import Faculty, Program, Student, StudentCharge, StudentPeriodRecord, University, User
from app.seed.generator import SyntheticUniversity, purge_institution_data


def test_generated_university_is_coherent(app):
    university = University(name="Demo", short_name="DM", email_domain="demo.edu.co")
    db.session.add(university)
    db.session.flush()
    summary = SyntheticUniversity(university, students=80, seed=7, as_of=date(2026, 10, 1)).run()
    db.session.commit()

    assert summary.students == 80
    emails = db.session.scalars(select(User.email)).all()
    assert len(emails) == len(set(emails))
    assert all(email.endswith("@demo.edu.co") for email in emails)
    # Every student belongs to a program of a faculty of this university.
    orphan = db.session.scalar(
        select(func.count()).select_from(Student).join(Program).join(Faculty).where(Faculty.university_id != university.id)
    )
    assert orphan == 0
    # Only enrolled periods are billed.
    billed_without_enrollment = db.session.scalar(
        select(func.count())
        .select_from(StudentCharge)
        .join(
            StudentPeriodRecord,
            (StudentPeriodRecord.student_id == StudentCharge.student_id) & (StudentPeriodRecord.period_id == StudentCharge.period_id),
        )
        .where(StudentPeriodRecord.status.not_in(("activo", "graduado")))
    )
    assert billed_without_enrollment == 0

    # Same seed, same data.
    purge_institution_data(university)
    again = SyntheticUniversity(university, students=80, seed=7, as_of=date(2026, 10, 1)).run()
    assert again == summary
