"""Synthetic university generator.

Builds a coherent institution on top of an existing University (created with
`flask unihub setup-university`):

    periods → faculties → programs → subjects + pénsum → professors (+ deans,
    directors) → students with a simulated history per period → sections,
    enrollments, assessments, grades, attendance → tuition, charges, payments

Every student follows one simulated trajectory (entry, progress, leave,
desertion or graduation), and every metric is derived from that trajectory, so
growth, retention, desertion, performance and finances agree with each other.
Deterministic for a given seed and reference date.
"""
from __future__ import annotations

import random
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import delete, insert, select

from ..extensions import db
from ..models import (
    AcademicPeriod,
    Activity,
    Assessment,
    Attendance,
    ClassSession,
    Conversation,
    SectionMeeting,
    StoredFile,
    Submission,
    CourseSection,
    Enrollment,
    Faculty,
    Grade,
    Payment,
    Professor,
    Profile,
    Program,
    ProgramCurriculum,
    RoleAssignment,
    Student,
    StudentCharge,
    StudentPeriodRecord,
    Subject,
    TuitionFee,
    University,
    User,
    UserSession,
)
from ..services.institutional_email import local_part_base
from . import catalog
from .names import FEMALE_NAMES, MALE_NAMES, SURNAMES

FIRST_YEAR = 2019
LAST_YEAR = 2026
TRACKED_PERIODS = 6  # periods with records, grades and finances (2024-1 … 2026-2)
PROFESSORS_PER_PROGRAM = 6
ASSESSMENTS = [("Primer corte", 30, 5), ("Segundo corte", 30, 10), ("Examen final", 40, 17)]
WEEKS_PER_PERIOD = 16
SECTION_SIZE = 40
GROUP_CODES = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
# Two-hour blocks, Monday to Saturday: every group meets twice a week.
BLOCKS = [(7, 9), (9, 11), (11, 13), (14, 16), (16, 18), (18, 20), (20, 22)]
SLOTS = [(day, time(start), time(end)) for start, end in BLOCKS for day in range(1, 7)]
AFTERNOON = 3 * 6  # index of the first 14:00 slot: group B of the open offer starts there


def _money(value: float) -> Decimal:
    """Rounded to the nearest thousand pesos."""
    thousands = Decimal(str(value)) / 1000
    return thousands.quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 1000


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class EmailAllocator:
    """Same rule as services.institutional_email, kept in memory for bulk loads."""

    def __init__(self, domain: str, existing: set[str]) -> None:
        self.domain = domain
        self.taken: dict[str, set[int]] = defaultdict(set)
        self.used = set(existing)

    def allocate(self, given: str, first: str, second: str | None) -> str:
        base = local_part_base(given, first, second)
        number = 1
        while number in self.taken[base] or f"{base}{number}@{self.domain}" in self.used:
            number += 1
        self.taken[base].add(number)
        email = f"{base}{number}@{self.domain}"
        self.used.add(email)
        return email


@dataclass
class Person:
    profile_id: uuid.UUID
    user_id: uuid.UUID
    given: str
    first: str
    second: str


@dataclass
class SimStudent:
    student_id: uuid.UUID
    program_code: str
    program_id: uuid.UUID
    ability: float
    entry_index: int
    scholarship: int
    history: list[tuple[int, int, str]] = field(default_factory=list)  # (period index, level, status)


@dataclass
class SeedSummary:
    periods: int = 0
    faculties: int = 0
    programs: int = 0
    subjects: int = 0
    professors: int = 0
    students: int = 0
    active_students: int = 0
    sections: int = 0
    enrollments: int = 0
    grades: int = 0
    attendance: int = 0
    charges: int = 0
    payments: int = 0
    activities: int = 0
    submissions: int = 0
    offer_sections: int = 0


class SyntheticUniversity:
    def __init__(self, university: University, students: int = 500, seed: int = 2026, as_of: date | None = None) -> None:
        self.university = university
        self.student_count = students
        self.rng = random.Random(seed)
        self.as_of = as_of or date.today()
        self.summary = SeedSummary()
        self.periods: list[AcademicPeriod] = []
        self.programs: dict[str, Program] = {}
        self.program_faculty: dict[str, uuid.UUID] = {}
        self.program_difficulty: dict[str, float] = {}
        self.curriculum: dict[str, list[list[tuple[uuid.UUID, int, bool]]]] = {}
        self.faculty_professors: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
        self.faculty_codes: dict[uuid.UUID, str] = {}
        self.subject_names: dict[uuid.UUID, str] = {}
        self.current_sections: list[dict] = []
        self.documents: set[str] = set()
        existing = set(db.session.scalars(select(User.email).where(User.university_id == university.id)))
        self.emails = EmailAllocator(university.email_domain, existing)

    # ------------------------------------------------------------------ helpers

    def _document(self, prefix: str) -> str:
        while True:
            number = f"{prefix}{self.rng.randint(10_000_000, 99_999_999)}"
            if number not in self.documents:
                self.documents.add(number)
                return number

    def _new_person(self, birth_year: int, prefix: str, profiles: list, users: list) -> Person:
        female = self.rng.random() < 0.55
        pool = FEMALE_NAMES if female else MALE_NAMES
        given = self.rng.choice(pool)
        if self.rng.random() < 0.45:
            second_name = self.rng.choice(pool)
            if second_name != given:
                given = f"{given} {second_name}"
        first, second = self.rng.sample(SURNAMES, 2)
        profile_id, user_id = uuid.uuid4(), uuid.uuid4()
        profiles.append(
            {
                "id": profile_id,
                "university_id": self.university.id,
                "given_names": given,
                "first_surname": first,
                "second_surname": second,
                "document_type": "CC" if birth_year < LAST_YEAR - 17 else "TI",
                "document_number": self._document(prefix),
                "birth_date": date(birth_year, self.rng.randint(1, 12), self.rng.randint(1, 28)),
                "gender": "F" if female else "M",
                "is_synthetic": True,
            }
        )
        users.append(
            {
                "id": user_id,
                "university_id": self.university.id,
                "profile_id": profile_id,
                "email": self.emails.allocate(given, first, second),
                "status": "pending",
            }
        )
        return Person(profile_id, user_id, given, first, second)

    # ------------------------------------------------------------------- stages

    def build_periods(self) -> None:
        rows = []
        for year in range(FIRST_YEAR, LAST_YEAR + 1):
            for term in (1, 2):
                starts = date(year, 2, 2) if term == 1 else date(year, 8, 3)
                ends = date(year, 6, 12) if term == 1 else date(year, 12, 4)
                rows.append(
                    AcademicPeriod(
                        university_id=self.university.id,
                        code=f"{year}-{term}",
                        year=year,
                        term=term,
                        starts_on=starts,
                        ends_on=ends,
                        is_current=False,
                    )
                )
        current = next((p for p in rows if p.starts_on <= self.as_of <= p.ends_on), None)
        current = current or max((p for p in rows if p.starts_on <= self.as_of), key=lambda p: p.starts_on)
        current.is_current = True
        db.session.add_all(rows)
        db.session.flush()
        self.periods = [p for p in rows if p.starts_on <= current.starts_on]
        self.summary.periods = len(rows)

    def build_structure(self) -> None:
        subject_rows, curriculum_rows = [], []
        for f_code, f_name, programs in catalog.FACULTIES:
            faculty = Faculty(university_id=self.university.id, name=f_name, code=f_code)
            db.session.add(faculty)
            db.session.flush()
            self.faculty_codes[faculty.id] = f_code
            self.summary.faculties += 1
            for p_code, p_name, duration, _weight, difficulty in programs:
                program = Program(faculty_id=faculty.id, name=p_name, code=p_code, duration_semesters=duration)
                db.session.add(program)
                db.session.flush()
                self.programs[p_code] = program
                self.program_faculty[p_code] = faculty.id
                self.program_difficulty[p_code] = difficulty
                self.summary.programs += 1
                levels = []
                for level, names in enumerate(catalog.CURRICULA[p_code], start=1):
                    entries = []
                    for i, raw in enumerate(names, start=1):
                        subject_id = uuid.uuid4()
                        hard = raw.startswith("*")
                        subject_rows.append(
                            {
                                "id": subject_id,
                                "university_id": self.university.id,
                                "faculty_id": faculty.id,
                                "code": f"{p_code}{level:02d}{i}",
                                "name": raw.lstrip("*"),
                                "credits": catalog.credits_for(raw),
                            }
                        )
                        self.subject_names[subject_id] = raw.lstrip("*")
                        curriculum_rows.append(
                            {"id": uuid.uuid4(), "program_id": program.id, "subject_id": subject_id, "semester_level": level, "is_required": "Electiva" not in raw}
                        )
                        entries.append((subject_id, catalog.credits_for(raw), hard))
                    levels.append(entries)
                self.curriculum[p_code] = levels
        db.session.execute(insert(Subject), subject_rows)
        db.session.execute(insert(ProgramCurriculum), curriculum_rows)
        self.summary.subjects = len(subject_rows)

    def build_staff(self) -> None:
        profiles, users, professors, roles = [], [], [], []
        degrees = ["especializacion", "maestria", "maestria", "maestria", "doctorado", "doctorado"]
        staff_by_faculty: dict[uuid.UUID, list[tuple[uuid.UUID, Person, str]]] = defaultdict(list)
        for p_code, program in self.programs.items():
            faculty_id = self.program_faculty[p_code]
            for _ in range(PROFESSORS_PER_PROGRAM):
                person = self._new_person(self.rng.randint(1962, 1994), "7", profiles, users)
                professor_id = uuid.uuid4()
                degree = self.rng.choice(degrees)
                hired = date(self.rng.randint(2008, 2023), self.rng.randint(1, 12), 1)
                professors.append(
                    {
                        "id": professor_id,
                        "university_id": self.university.id,
                        "profile_id": person.profile_id,
                        "faculty_id": faculty_id,
                        "employment": "planta" if self.rng.random() < 0.6 else "catedra",
                        "academic_degree": degree,
                        "hired_on": hired,
                    }
                )
                roles.append(
                    {"id": uuid.uuid4(), "user_id": person.user_id, "role": "profesor", "university_id": self.university.id, "starts_on": hired}
                )
                self.faculty_professors[faculty_id].append(professor_id)
                staff_by_faculty[faculty_id].append((professor_id, person, degree))
        db.session.execute(insert(Profile), profiles)
        db.session.execute(insert(User), users)
        db.session.execute(insert(Professor), professors)
        self.summary.professors = len(professors)

        # Deans: the most qualified professor of each faculty. Directors: another
        # professor of the same faculty for each program.
        rank = {"doctorado": 3, "maestria": 2, "especializacion": 1}
        appointed = date(2024, 1, 15)
        for faculty_id, staff in staff_by_faculty.items():
            ordered = sorted(staff, key=lambda s: (-rank[s[2]], s[1].first))
            dean = ordered[0]
            roles.append(
                {"id": uuid.uuid4(), "user_id": dean[1].user_id, "role": "decano", "university_id": self.university.id, "faculty_id": faculty_id, "starts_on": appointed}
            )
            candidates = [s for s in ordered[1:]]
            for p_code, program in self.programs.items():
                if self.program_faculty[p_code] != faculty_id:
                    continue
                director = candidates.pop(0)
                roles.append(
                    {"id": uuid.uuid4(), "user_id": director[1].user_id, "role": "director", "university_id": self.university.id, "faculty_id": None, "program_id": program.id, "starts_on": appointed}
                )
        db.session.execute(insert(RoleAssignment), [{"faculty_id": None, "program_id": None, **r} for r in roles])

    def _simulate(self, student: SimStudent, duration: int) -> None:
        """One trajectory: each period the student advances, takes leave, drops out or graduates."""
        last = len(self.all_periods) - 1
        level = 1
        for index in range(student.entry_index, last + 1):
            if index > student.entry_index:
                if student.history[-1][2] == "activo":
                    level += 1
                # Weaker students and first semesters carry more desertion risk.
                risk = 0.022 + 0.18 * max(0.0, 0.62 - student.ability) + (0.035 if level <= 3 else 0.0)
                roll = self.rng.random()
                if roll < risk:
                    student.history.append((index, level, "retirado"))
                    return
                if roll < risk + 0.012:
                    student.history.append((index, level, "aplazado"))
                    continue
            status = "graduado" if level >= duration and index < last else "activo"
            student.history.append((index, level, status))
            if status == "graduado":
                return

    def build_students(self) -> list[SimStudent]:
        self.all_periods = list(
            db.session.scalars(
                select(AcademicPeriod).where(AcademicPeriod.university_id == self.university.id).order_by(AcademicPeriod.starts_on)
            )
        )
        self.all_periods = [p for p in self.all_periods if p.starts_on <= self.periods[-1].starts_on]
        program_codes = [code for _, _, programs in catalog.FACULTIES for code, *_ in programs]
        weights = [w for _, _, programs in catalog.FACULTIES for _, _, _, w, _ in programs]
        durations = {code: d for _, _, programs in catalog.FACULTIES for code, _, d, _, _ in programs}
        # Cohorts grow about 4.5% per semester: a steadily growing university.
        entry_weights = [1.045**i for i in range(len(self.all_periods))]

        profiles, users, students, roles = [], [], [], []
        sims: list[SimStudent] = []
        sequence: dict[str, int] = defaultdict(int)
        for _ in range(self.student_count):
            code = self.rng.choices(program_codes, weights)[0]
            entry_index = self.rng.choices(range(len(self.all_periods)), entry_weights)[0]
            entry = self.all_periods[entry_index]
            person = self._new_person(entry.year - self.rng.choice([17, 17, 18, 18, 18, 19, 20, 22, 25]), "1", profiles, users)
            sim = SimStudent(
                student_id=uuid.uuid4(),
                program_code=code,
                program_id=self.programs[code].id,
                ability=_clamp(self.rng.gauss(0.63, 0.16), 0.12, 0.98),
                entry_index=entry_index,
                scholarship=self.rng.choice([10, 15, 20, 25, 30, 50]) if self.rng.random() < 0.2 else 0,
            )
            self._simulate(sim, durations[code])
            last_index, last_level, last_status = sim.history[-1]
            sequence[f"{entry.code}{code}"] += 1
            students.append(
                {
                    "id": sim.student_id,
                    "university_id": self.university.id,
                    "profile_id": person.profile_id,
                    "program_id": sim.program_id,
                    "student_code": f"{entry.year}{entry.term}{code}{sequence[f'{entry.code}{code}']:03d}",
                    "entry_period_id": entry.id,
                    "current_level": max(1, last_level),
                    "status": last_status,
                }
            )
            ended = None if last_status in ("activo", "aplazado") else self.all_periods[last_index].ends_on
            roles.append(
                {"id": uuid.uuid4(), "user_id": person.user_id, "role": "estudiante", "university_id": self.university.id, "faculty_id": None, "program_id": None, "starts_on": entry.starts_on, "ends_on": ended}
            )
            sims.append(sim)
        db.session.execute(insert(Profile), profiles)
        db.session.execute(insert(User), users)
        db.session.execute(insert(Student), students)
        db.session.execute(insert(RoleAssignment), roles)
        self.summary.students = len(students)
        self.summary.active_students = sum(1 for s in students if s["status"] == "activo")
        return sims

    # ------------------------------------------------------------ timetabling

    def _place(self, period_id: uuid.UUID, faculty_id: uuid.UUID, preferred: uuid.UUID | None, cohort: tuple,
               busy: dict, rooms: dict, faculty_code: str, offset: int = 0) -> tuple[uuid.UUID, list[tuple[int, time, time, str | None]]]:
        """A professor and two weekly slots that clash with nothing: the professor, the cohort or the room."""
        staff = list(self.faculty_professors[faculty_id])
        staff.sort(key=lambda pid: len(busy[(period_id, pid)]))
        if preferred in staff:
            staff.remove(preferred)
            staff.insert(0, preferred)
        cohort_busy = busy[cohort]
        for professor in staff:
            taken = busy[(period_id, professor)] | cohort_busy
            # An offset starts the search later in the week grid (afternoon groups for the evening lane).
            ordered = SLOTS[offset:] + SLOTS[:offset]
            free = [slot for slot in ordered if slot not in taken]
            if len(free) < 2:
                continue
            first = free[0]
            # Second session on another day, same block when possible (Mon/Wed, Tue/Thu…).
            second = next((s for s in free[1:] if s[0] != first[0] and s[1] == first[1]), None)
            second = second or next((s for s in free[1:] if s[0] != first[0]), free[1])
            chosen = sorted([first, second])
            placed = []
            virtual = self.rng.random() < 0.08
            for day, start, end in chosen:
                room = None
                if not virtual:
                    used = rooms[(period_id, day, start)]
                    n = 1
                    while f"{faculty_code}-{100 + n}" in used:
                        n += 1
                    room = f"{faculty_code}-{100 + n}"
                    used.add(room)
                busy[(period_id, professor)].add((day, start, end))
                cohort_busy.add((day, start, end))
                placed.append((day, start, end, room))
            return professor, placed
        raise RuntimeError("No hay franjas libres para programar un grupo; amplía SLOTS o PROFESSORS_PER_PROGRAM.")

    @staticmethod
    def _session_dates(period: AcademicPeriod, weekday: int, until: date) -> list[date]:
        dates = []
        for week in range(WEEKS_PER_PERIOD):
            week_start = period.starts_on + timedelta(weeks=week)
            day = week_start + timedelta(days=(weekday - week_start.isoweekday()) % 7)
            if day < min(until, period.ends_on):
                dates.append(day)
        return dates

    def build_academics(self, sims: list[SimStudent]) -> None:
        tracked = self.all_periods[-TRACKED_PERIODS:]
        tracked_index = {p.id: i for i, p in enumerate(self.all_periods)}
        professor_for_subject: dict[uuid.UUID, uuid.UUID] = {}
        records, sections, meetings, class_sessions = [], [], [], []
        enrollments, assessments, grades, attendance = [], [], [], []
        busy: dict = defaultdict(set)
        rooms: dict = defaultdict(set)
        self.current_sections: list[dict] = []

        for period in tracked:
            index = tracked_index[period.id]
            closed = period.ends_on < self.as_of
            groups: dict[tuple[str, int], list[SimStudent]] = defaultdict(list)
            period_results: dict[uuid.UUID, list[tuple[float | None, int]]] = defaultdict(list)
            states = {}
            for sim in sims:
                state = next((h for h in sim.history if h[0] == index), None)
                if not state:
                    continue
                states[sim.student_id] = state
                if state[2] in ("activo", "graduado"):
                    groups[(sim.program_code, state[1])].append(sim)

            for (code, level), members in groups.items():
                faculty_id = self.program_faculty[code]
                faculty_code = self.faculty_codes[faculty_id]
                # Large cohorts are split into groups of at most SECTION_SIZE; a student keeps the same group letter
                # for every subject of their level, so their own timetable never clashes.
                chunks = max(1, -(-len(members) // SECTION_SIZE))
                cohort_groups = [members[i::chunks] for i in range(chunks)]
                for subject_id, credits, hard in self.curriculum[code][level - 1]:
                    if subject_id not in professor_for_subject:
                        professor_for_subject[subject_id] = self.rng.choice(self.faculty_professors[faculty_id])
                    # A few subjects change teacher between periods.
                    if self.rng.random() < 0.15:
                        professor_for_subject[subject_id] = self.rng.choice(self.faculty_professors[faculty_id])
                    for g, group_members in enumerate(cohort_groups):
                        professor, slots = self._place(
                            period.id, faculty_id, professor_for_subject[subject_id] if g == 0 else None,
                            (period.id, code, level, g), busy, rooms, faculty_code,
                        )
                        section_id = uuid.uuid4()
                        section = {
                            "id": section_id,
                            "subject_id": subject_id,
                            "period_id": period.id,
                            "program_id": self.programs[code].id,
                            "professor_id": professor,
                            "group_code": GROUP_CODES[g],
                            "capacity": SECTION_SIZE,
                            "status": "publicado",
                            "modality": "presencial" if slots[0][3] else "virtual",
                        }
                        sections.append(section)
                        for day, start, end, room in slots:
                            meetings.append({"id": uuid.uuid4(), "section_id": section_id, "weekday": day,
                                             "starts_at": start, "ends_at": end, "room": room})
                        assessment_ids = []
                        for name, weight, week in ASSESSMENTS:
                            assessment_id = uuid.uuid4()
                            due = period.starts_on + timedelta(weeks=week)
                            assessments.append({"id": assessment_id, "section_id": section_id, "name": name, "weight": weight,
                                                "due_on": due, "is_published": due < self.as_of})
                            assessment_ids.append((assessment_id, weight, due))
                        # One recorded session a week, on the group's first meeting day.
                        session_ids = []
                        for session_date in self._session_dates(period, slots[0][0], self.as_of):
                            session_id = uuid.uuid4()
                            class_sessions.append({"id": session_id, "section_id": section_id, "session_date": session_date})
                            session_ids.append((session_id, session_date))
                        section_enrollments = []
                        for sim in group_members:
                            enrollment_id = uuid.uuid4()
                            mean = 1.5 + 3.4 * sim.ability - (0.35 if hard else 0.0) - self.program_difficulty[code]
                            weighted, total_weight = 0.0, 0
                            for assessment_id, weight, due in assessment_ids:
                                if due >= self.as_of:
                                    continue
                                score = round(_clamp(self.rng.gauss(mean, 0.55), 0.0, 5.0), 1)
                                grades.append({"id": uuid.uuid4(), "assessment_id": assessment_id, "enrollment_id": enrollment_id, "score": score})
                                weighted += score * weight
                                total_weight += weight
                            final = round(weighted / total_weight, 2) if closed and total_weight == 100 else None
                            enrollments.append(
                                {
                                    "id": enrollment_id,
                                    "section_id": section_id,
                                    "student_id": sim.student_id,
                                    "status": "inscrito",
                                    "final_grade": final,
                                    "passed": (final >= 3.0) if final is not None else None,
                                }
                            )
                            section_enrollments.append((enrollment_id, sim))
                            period_results[sim.student_id].append((final, credits))
                            present = 0.70 + 0.27 * sim.ability
                            for session_id, session_date in session_ids:
                                roll = self.rng.random()
                                status = (
                                    "presente" if roll < present
                                    else "tarde" if roll < present + 0.05
                                    else "justificada" if roll < present + 0.08
                                    else "ausente"
                                )
                                attendance.append(
                                    {"id": uuid.uuid4(), "section_id": section_id, "enrollment_id": enrollment_id,
                                     "session_id": session_id, "session_date": session_date, "status": status}
                                )
                        if period.is_current:
                            self.current_sections.append({"section": section, "enrollments": section_enrollments, "slots": slots})

            for sim in sims:
                state = states.get(sim.student_id)
                if not state:
                    continue
                results = period_results.get(sim.student_id, [])
                graded = [(g, c) for g, c in results if g is not None]
                gpa = round(sum(g * c for g, c in graded) / sum(c for _, c in graded), 2) if graded else None
                records.append(
                    {
                        "id": uuid.uuid4(),
                        "student_id": sim.student_id,
                        "period_id": period.id,
                        "program_id": sim.program_id,
                        "semester_level": max(1, state[1]),
                        "status": state[2],
                        "is_new": index == sim.entry_index,
                        "period_gpa": gpa,
                        "credits_attempted": sum(c for _, c in results),
                        "credits_passed": sum(c for g, c in graded if g >= 3.0),
                    }
                )

        for model, rows in (
            (StudentPeriodRecord, records),
            (CourseSection, sections),
            (SectionMeeting, meetings),
            (ClassSession, class_sessions),
            (Enrollment, enrollments),
            (Assessment, assessments),
            (Grade, grades),
            (Attendance, attendance),
        ):
            for start in range(0, len(rows), 5000):
                db.session.execute(insert(model), rows[start : start + 5000])
        self.summary.sections = len(sections)
        self.summary.enrollments = len(enrollments)
        self.summary.grades = len(grades)
        self.summary.attendance = len(attendance)
        self.records = records

    def build_coursework(self) -> None:
        """Two activities per current group (one already due, one coming) and real hand-ins for the past one."""
        current = next((p for p in self.periods if p.is_current), None)
        if not current:
            return
        from datetime import datetime, timezone

        activities, submissions = [], []
        reference = datetime.combine(self.as_of, time(12, 0), tzinfo=timezone.utc)
        span = max(1, (current.ends_on - current.starts_on).days)

        def cut_of(moment: datetime) -> int:
            """The third of the period a date falls in: corte 1, 2 or 3."""
            return min(3, max(1, 1 + 3 * (moment.date() - current.starts_on).days // span))

        for entry in self.current_sections:
            section = entry["section"]
            past_due = reference - timedelta(days=self.rng.randint(3, 20))
            upcoming = reference + timedelta(days=self.rng.randint(4, 25))
            past_id, next_id = uuid.uuid4(), uuid.uuid4()
            subject_name = self.subject_names[section["subject_id"]]
            activities.append({
                "id": past_id, "section_id": section["id"], "kind": "tarea",
                "cut": cut_of(past_due), "title": f"Taller de {subject_name.lower()}",
                "description": "Resuelve los ejercicios del taller y entrega tu solución.",
                "instructions": "Trabajo individual. Puedes entregar un documento o escribir tu respuesta.",
                "publish_at": past_due - timedelta(days=10), "due_at": past_due, "max_score": Decimal("5.0"),
                "status": "publicada", "accepts_files": True, "accepts_text": True,
            })
            activities.append({
                "id": next_id, "section_id": section["id"], "kind": "proyecto",
                "cut": cut_of(upcoming), "title": f"Proyecto de {subject_name.lower()}",
                "description": "Proyecto aplicado del corte en curso.",
                "instructions": "Entrega el informe del proyecto en PDF.",
                "publish_at": reference - timedelta(days=5), "due_at": upcoming, "max_score": Decimal("5.0"),
                "status": "publicada", "accepts_files": True, "accepts_text": False,
            })
            for title, description, cut in (
                ("Presentación del profesor", "Bienvenida al curso: quién soy, cómo trabajaremos y cómo contactarme.", None),
                (f"Guía de estudio del primer corte", f"Temas y lecturas de {subject_name.lower()} para el primer corte.", 1),
            ):
                activities.append({
                    "id": uuid.uuid4(), "section_id": section["id"], "kind": "material", "cut": cut, "title": title,
                    "description": description, "instructions": None, "publish_at": current.starts_on, "due_at": None,
                    "max_score": None, "status": "publicada", "accepts_files": False, "accepts_text": False,
                })
            for enrollment_id, sim in entry["enrollments"]:
                if self.rng.random() > 0.25 + 0.7 * sim.ability:
                    continue
                late = self.rng.random() < 0.1
                submitted = past_due + timedelta(hours=self.rng.randint(1, 30)) if late else past_due - timedelta(hours=self.rng.randint(1, 96))
                reviewed = self.rng.random() < 0.6
                score = round(_clamp(self.rng.gauss(1.6 + 3.3 * sim.ability, 0.5), 0.0, 5.0), 1)
                submissions.append({
                    "id": uuid.uuid4(), "activity_id": past_id, "enrollment_id": enrollment_id,
                    "text_answer": "Entrega del taller.", "submitted_at": submitted,
                    "status": "revisada" if reviewed else "entregada",
                    "score": score if reviewed else None, "feedback": "Buen trabajo; revisa el procedimiento." if reviewed else None,
                    "reviewed_at": submitted + timedelta(days=2) if reviewed else None,
                })
        for model, rows in ((Activity, activities), (Submission, submissions)):
            for start in range(0, len(rows), 5000):
                db.session.execute(insert(model), rows[start : start + 5000])
        self.summary.activities = len(activities)
        self.summary.submissions = len(submissions)

    def build_offer(self) -> None:
        """The next period, open for enrolment, with two published groups per pénsum subject."""
        current = next((p for p in self.periods if p.is_current), None)
        if not current:
            return
        year, term = (current.year, 2) if current.term == 1 else (current.year + 1, 1)
        code = f"{year}-{term}"
        nxt = db.session.scalar(
            select(AcademicPeriod).where(AcademicPeriod.university_id == self.university.id, AcademicPeriod.code == code)
        )
        if not nxt:
            nxt = AcademicPeriod(
                university_id=self.university.id, code=code, year=year, term=term,
                starts_on=date(year, 2, 2) if term == 1 else date(year, 8, 3),
                ends_on=date(year, 6, 12) if term == 1 else date(year, 12, 4), is_current=False,
            )
            db.session.add(nxt)
            db.session.flush()
        nxt.enrollment_open = True
        busy: dict = defaultdict(set)
        rooms: dict = defaultdict(set)
        sections, meetings = [], []
        for code_, levels in self.curriculum.items():
            faculty_id = self.program_faculty[code_]
            for level, subjects in enumerate(levels, start=1):
                for subject_id, _, _ in subjects:
                    for g in range(2):
                        # Different groups of a subject sit in different cohort lanes so students can compare times.
                        professor, slots = self._place(nxt.id, faculty_id, None, (nxt.id, code_, level, g), busy, rooms,
                                                       self.faculty_codes[faculty_id], offset=g * AFTERNOON)
                        section_id = uuid.uuid4()
                        sections.append({
                            "id": section_id, "subject_id": subject_id, "period_id": nxt.id, "program_id": self.programs[code_].id,
                            "professor_id": professor, "group_code": GROUP_CODES[g], "capacity": SECTION_SIZE,
                            "status": "publicado", "modality": "presencial" if slots[0][3] else "virtual",
                        })
                        for day, start, end, room in slots:
                            meetings.append({"id": uuid.uuid4(), "section_id": section_id, "weekday": day,
                                             "starts_at": start, "ends_at": end, "room": room})
        for model, rows in ((CourseSection, sections), (SectionMeeting, meetings)):
            for start in range(0, len(rows), 5000):
                db.session.execute(insert(model), rows[start : start + 5000])
        self.summary.offer_sections = len(sections)

    def build_finances(self, sims: list[SimStudent]) -> None:
        tracked = self.all_periods[-TRACKED_PERIODS:]
        by_id = {s.student_id: s for s in sims}
        tuition_rows, charges, payments = [], [], []
        tuition: dict[tuple[str, uuid.UUID], Decimal] = {}
        for period in tracked:
            for code, program in self.programs.items():
                base = catalog.TUITION_2026.get(code, catalog.DEFAULT_TUITION_2026)
                amount = _money(base / ((1 + catalog.YEARLY_TUITION_INCREASE) ** (LAST_YEAR - period.year)))
                tuition[(code, period.id)] = amount
                tuition_rows.append({"id": uuid.uuid4(), "program_id": program.id, "period_id": period.id, "amount": amount})

        period_by_id = {p.id: p for p in tracked}
        for record in self.records:
            if record["status"] not in ("activo", "graduado"):
                continue
            period = period_by_id[record["period_id"]]
            sim = by_id[record["student_id"]]
            gross = tuition[(sim.program_code, period.id)]
            discount = _money(float(gross) * sim.scholarship / 100)
            net = gross - discount
            charge_id = uuid.uuid4()
            due = period.starts_on + timedelta(days=15)
            roll = self.rng.random()
            in_progress = period.ends_on >= self.as_of
            paid_share = 1.0 if roll < (0.80 if in_progress else 0.94) else (
                self.rng.uniform(0.35, 0.8) if roll < (0.92 if in_progress else 0.985) else 0.0
            )
            paid_total = Decimal(0)
            if paid_share > 0:
                total = net if paid_share == 1.0 else _money(float(net) * paid_share)
                if self.rng.random() < 0.3 and paid_share == 1.0:
                    first = _money(float(total) / 2)
                    installments = [first, total - first]
                else:
                    installments = [total]
                for i, amount in enumerate(installments):
                    if amount <= 0:
                        continue
                    paid_on = min(self.as_of, period.starts_on + timedelta(days=self.rng.randint(-25, 10) + 45 * i))
                    payments.append(
                        {
                            "id": uuid.uuid4(),
                            "charge_id": charge_id,
                            "amount": amount,
                            "paid_on": paid_on,
                            "method": self.rng.choices(
                                ["transferencia", "tarjeta", "efectivo", "credito_educativo"], [45, 30, 5, 20]
                            )[0],
                        }
                    )
                    paid_total += amount
            status = "pagado" if paid_total >= net else ("parcial" if paid_total > 0 else "pendiente")
            charges.append(
                {
                    "id": charge_id,
                    "student_id": sim.student_id,
                    "period_id": period.id,
                    "concept": "matricula",
                    "gross_amount": gross,
                    "discount_amount": discount,
                    "net_amount": net,
                    "due_on": due,
                    "status": status,
                }
            )
        db.session.execute(insert(TuitionFee), tuition_rows)
        db.session.execute(insert(StudentCharge), charges)
        if payments:
            db.session.execute(insert(Payment), payments)
        self.summary.charges = len(charges)
        self.summary.payments = len(payments)

    def run(self) -> SeedSummary:
        self.build_periods()
        self.build_structure()
        self.build_staff()
        sims = self.build_students()
        self.build_academics(sims)
        self.build_coursework()
        self.build_offer()
        self.build_finances(sims)
        db.session.flush()
        return self.summary


def purge_institution_data(university: University) -> None:
    """Deletes everything under a university except the university itself and the rector's account."""
    uid = university.id
    rector_users = select(RoleAssignment.user_id).where(RoleAssignment.university_id == uid, RoleAssignment.role == "rector")
    rector_profiles = select(User.profile_id).where(User.id.in_(rector_users))
    period_ids = select(AcademicPeriod.id).where(AcademicPeriod.university_id == uid)
    program_ids = select(Program.id).join(Faculty).where(Faculty.university_id == uid)
    section_ids = select(CourseSection.id).where(CourseSection.period_id.in_(period_ids))
    student_ids = select(Student.id).where(Student.university_id == uid)

    statements = [
        delete(Payment).where(Payment.charge_id.in_(select(StudentCharge.id).where(StudentCharge.student_id.in_(student_ids)))),
        delete(StudentCharge).where(StudentCharge.student_id.in_(student_ids)),
        delete(TuitionFee).where(TuitionFee.period_id.in_(period_ids)),
        delete(Attendance).where(Attendance.section_id.in_(section_ids)),
        delete(Grade).where(Grade.assessment_id.in_(select(Assessment.id).where(Assessment.section_id.in_(section_ids)))),
        delete(Assessment).where(Assessment.section_id.in_(section_ids)),
        delete(Enrollment).where(Enrollment.section_id.in_(section_ids)),
        delete(CourseSection).where(CourseSection.period_id.in_(period_ids)),
        delete(Conversation).where(Conversation.university_id == uid),
        delete(StoredFile).where(StoredFile.university_id == uid),
        delete(StudentPeriodRecord).where(StudentPeriodRecord.period_id.in_(period_ids)),
        delete(ProgramCurriculum).where(ProgramCurriculum.program_id.in_(program_ids)),
        delete(Subject).where(Subject.university_id == uid),
        delete(RoleAssignment).where(RoleAssignment.university_id == uid, RoleAssignment.role != "rector"),
        delete(UserSession).where(UserSession.user_id.in_(select(User.id).where(User.university_id == uid, User.id.not_in(rector_users)))),
        delete(Student).where(Student.university_id == uid),
        delete(Professor).where(Professor.university_id == uid),
        delete(User).where(User.university_id == uid, User.id.not_in(rector_users)),
        delete(Profile).where(Profile.university_id == uid, Profile.id.not_in(rector_profiles)),
        delete(Program).where(Program.id.in_(program_ids)),
        delete(Faculty).where(Faculty.university_id == uid),
        delete(AcademicPeriod).where(AcademicPeriod.university_id == uid),
    ]
    for stmt in statements:
        db.session.execute(stmt, execution_options={"synchronize_session": False})
