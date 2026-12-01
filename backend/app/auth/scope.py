"""Access scope: the part of the university a user may see.

RECTOR → whole university · DECANO → their faculty · DIRECTOR → their program
PROFESOR → their groups · ESTUDIANTE → their own records.
A user with several roles gets the union of their scopes.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import ColumnElement, false, or_, select, true

from ..extensions import db
from ..models import CourseSection, Enrollment, Faculty, Professor, Program, RoleAssignment, Student


@dataclass
class Scope:
    university_id: uuid.UUID
    whole_university: bool = False
    faculty_ids: set[uuid.UUID] = field(default_factory=set)
    program_ids: set[uuid.UUID] = field(default_factory=set)
    professor_id: uuid.UUID | None = None
    student_id: uuid.UUID | None = None

    @classmethod
    def from_assignments(cls, university_id: uuid.UUID, assignments: list[RoleAssignment], profile_id: uuid.UUID) -> Scope:
        scope = cls(university_id=university_id)
        for a in assignments:
            if a.role in ("rector", "admin"):
                scope.whole_university = True
            elif a.role == "decano" and a.faculty_id:
                scope.faculty_ids.add(a.faculty_id)
            elif a.role == "director" and a.program_id:
                scope.program_ids.add(a.program_id)
            elif a.role == "profesor":
                scope.professor_id = db.session.scalar(select(Professor.id).where(Professor.profile_id == profile_id))
            elif a.role == "estudiante":
                scope.student_id = db.session.scalar(select(Student.id).where(Student.profile_id == profile_id))
        return scope

    # --- Institution tree ----------------------------------------------------

    def allows_faculty(self, faculty: Faculty) -> bool:
        if faculty.university_id != self.university_id:
            return False
        return self.whole_university or faculty.id in self.faculty_ids

    def allows_program(self, program: Program) -> bool:
        if program.faculty.university_id != self.university_id:
            return False
        return self.whole_university or program.faculty_id in self.faculty_ids or program.id in self.program_ids

    def program_filter(self) -> ColumnElement[bool]:
        """WHERE clause for queries joined to Program."""
        if self.whole_university:
            return true()
        clauses = []
        if self.faculty_ids:
            clauses.append(Program.faculty_id.in_(self.faculty_ids))
        if self.program_ids:
            clauses.append(Program.id.in_(self.program_ids))
        return or_(*clauses) if clauses else false()

    # --- Students --------------------------------------------------------------

    def student_filter(self) -> ColumnElement[bool]:
        """WHERE clause for queries over Student (joined to Program)."""
        clauses = [Student.university_id == self.university_id]
        if self.whole_university:
            return clauses[0]
        visible = []
        if self.faculty_ids or self.program_ids:
            visible.append(self.program_filter())
        if self.professor_id:
            taught = (
                select(Enrollment.student_id)
                .join(CourseSection, CourseSection.id == Enrollment.section_id)
                .where(CourseSection.professor_id == self.professor_id)
            )
            visible.append(Student.id.in_(taught))
        if self.student_id:
            visible.append(Student.id == self.student_id)
        if not visible:
            return false()
        return or_(*visible) & clauses[0]

    # --- Groups (course sections) ----------------------------------------------

    def manages_program_id(self, program_id: uuid.UUID, faculty_id: uuid.UUID) -> bool:
        """Rector, the program's dean or its director."""
        return self.whole_university or faculty_id in self.faculty_ids or program_id in self.program_ids

    def teaches(self, section: CourseSection) -> bool:
        return self.professor_id is not None and section.professor_id == self.professor_id

    def enrolled_in(self, section: CourseSection) -> Enrollment | None:
        if not self.student_id:
            return None
        return db.session.scalar(
            select(Enrollment).where(
                Enrollment.section_id == section.id,
                Enrollment.student_id == self.student_id,
                Enrollment.status == "inscrito",
            )
        )

    def can_view_section(self, section: CourseSection, program: Program) -> bool:
        if program.faculty.university_id != self.university_id:
            return False
        return (
            self.manages_program_id(program.id, program.faculty_id)
            or self.teaches(section)
            or self.enrolled_in(section) is not None
        )

    def section_filter(self) -> ColumnElement[bool]:
        """WHERE clause for queries over CourseSection joined to Program."""
        clauses = []
        if self.whole_university:
            return true()
        if self.faculty_ids or self.program_ids:
            clauses.append(self.program_filter())
        if self.professor_id:
            clauses.append(CourseSection.professor_id == self.professor_id)
        if self.student_id:
            mine = select(Enrollment.section_id).where(
                Enrollment.student_id == self.student_id, Enrollment.status == "inscrito"
            )
            clauses.append(CourseSection.id.in_(mine))
        return or_(*clauses) if clauses else false()
