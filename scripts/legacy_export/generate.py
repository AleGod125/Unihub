#!/usr/bin/env python3
"""Genera la exportación heredada de la CUL en CSV.

No toca Postgres ni el ORM: escribe en streaming, de modo que la memoria no
crece con el número de estudiantes. Ver
docs/superpowers/specs/2026-10-07-export-legacy-10gb-design.md

    python3 generate.py --target-size 10GB --out ~/Documents/unihub-export-10gb
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import sys
import time
from datetime import date, datetime, timedelta

import catalog_ext as cat
import schedules as sch
from dirty import Dirt

FIRST_YEAR, LAST_YEAR = 2017, 2026
AS_OF = date(2026, 10, 7)
WEEKS = 16
ASSESSMENTS = (("Primer corte", 30, 5), ("Segundo corte", 30, 10), ("Examen final", 40, 15))
SECTION_CAPACITY = 40
DOMAIN = "cul.edu.co"
PERSONAL_EMAIL = "alejandroviolori@gmail.com"
LATIN1_FILE = "professors.csv"

TABLES = {
    "faculties": ["id", "code", "nombre", "activa", "created_at"],
    "programs": ["id", "faculty_id", "code", "nombre", "nivel", "modalidad", "jornada",
                 "duracion_semestres", "activo", "created_at"],
    "subjects": ["id", "faculty_id", "code", "nombre", "creditos", "created_at"],
    "program_curriculum": ["id", "program_id", "subject_id", "semestre", "obligatoria", "created_at"],
    "profiles": ["id", "nombres", "primer_apellido", "segundo_apellido", "tipo_documento",
                 "numero_documento", "fecha_nacimiento", "genero", "telefono",
                 "correo_personal", "created_at"],
    "users": ["id", "profile_id", "email_institucional", "estado", "ultimo_ingreso", "created_at"],
    "role_assignments": ["id", "user_id", "rol", "faculty_id", "program_id", "desde", "hasta", "created_at"],
    "professors": ["id", "profile_id", "faculty_id", "vinculacion", "titulo_maximo",
                   "fecha_contratacion", "activo", "created_at"],
    "students": ["id", "profile_id", "program_id", "codigo_estudiante", "periodo_ingreso",
                 "nivel_actual", "estado", "created_at"],
    "academic_periods": ["id", "code", "anio", "periodo", "inicia", "termina", "en_curso", "created_at"],
    "course_sections": ["id", "subject_id", "period_id", "program_id", "professor_id",
                        "grupo", "cupo", "created_at"],
    "section_schedules": ["id", "section_id", "dia_semana", "hora_inicio", "hora_fin", "aula", "created_at"],
    "enrollments": ["id", "section_id", "student_id", "estado", "nota_final", "aprobo", "created_at"],
    "assessments": ["id", "section_id", "nombre", "porcentaje", "fecha_limite", "created_at"],
    "grades": ["id", "assessment_id", "enrollment_id", "nota", "created_at"],
    "attendance": ["id", "section_id", "enrollment_id", "fecha_sesion", "estado", "created_at"],
    "student_period_records": ["id", "student_id", "period_id", "program_id", "semestre", "estado",
                               "es_nuevo", "promedio_periodo", "creditos_inscritos",
                               "creditos_aprobados", "created_at"],
    "tuition_fees": ["id", "program_id", "period_id", "valor", "created_at"],
    "student_charges": ["id", "student_id", "period_id", "concepto", "valor_bruto", "descuento",
                        "valor_neto", "fecha_limite", "estado", "created_at"],
    "payments": ["id", "charge_id", "valor", "fecha_pago", "medio", "created_at"],
}

MASK = (1 << 128) - 1


_SALTS = {}


def _salt(table):
    """hash() de Python es aleatorio por proceso; esto no."""
    if table not in _SALTS:
        _SALTS[table] = int(hashlib.md5(table.encode()).hexdigest()[:16], 16)
    return _SALTS[table]


def uid(table, n):
    """UUID determinista y barato: misma semilla, mismos identificadores."""
    h = (_salt(table) * 0x9E3779B97F4A7C15 + n * 0xC2B2AE3D27D4EB4F) & MASK
    s = "%032x" % h
    return "%s-%s-4%s-a%s-%s" % (s[0:8], s[8:12], s[13:16], s[17:20], s[20:32])


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def money(v):
    return round(v / 1000.0) * 1000


class Writers:
    """Un CSV por tabla, todos abiertos a la vez."""

    def __init__(self, out_dir):
        self.out_dir = out_dir
        self.files, self.w, self.rows = {}, {}, {}
        for name, header in TABLES.items():
            encoding = "latin-1" if name == LATIN1_FILE else "utf-8"
            f = open(os.path.join(out_dir, name + ".csv"), "w", newline="",
                     encoding=encoding, errors="replace")
            self.files[name] = f
            self.w[name] = csv.writer(f, lineterminator="\n")
            self.w[name].writerow(header)
            self.rows[name] = 0

    def add(self, table, row):
        self.w[table].writerow(row)
        self.rows[table] += 1

    def extend(self, table, rows):
        self.w[table].writerows(rows)
        self.rows[table] += len(rows)

    def close(self):
        for f in self.files.values():
            f.close()

    def total_bytes(self):
        return sum(os.path.getsize(os.path.join(self.out_dir, n + ".csv")) for n in TABLES)


# --------------------------------------------------------------------------
# Estructura: períodos, facultades, programas, asignaturas, pénsum
# --------------------------------------------------------------------------

def build_periods(w, dirt):
    periods = []
    n = 0
    for year in range(FIRST_YEAR, LAST_YEAR + 1):
        for term in (1, 2):
            starts = date(year, 2, 1) if term == 1 else date(year, 8, 1)
            ends = date(year, 6, 15) if term == 1 else date(year, 12, 10)
            current = starts <= AS_OF <= ends
            pid = uid("academic_periods", n)
            periods.append({"id": pid, "code": "%d-%d" % (year, term), "starts": starts,
                            "ends": ends, "current": current, "index": n})
            w.add("academic_periods", [pid, "%d-%d" % (year, term), year, term,
                                       dirt.date(starts), dirt.date(ends),
                                       "true" if current else "false", dirt.date(starts)])
            n += 1
    return periods


def build_structure(w, dirt):
    faculties, programs, subjects = [], [], {}
    fi = si = pi = ci = 0
    for fcode, fname, carreras in cat.FACULTIES:
        fid = uid("faculties", fi)
        faculties.append({"id": fid, "code": fcode, "name": fname})
        w.add("faculties", [fid, fcode, dirt.name(fname), "true", dirt.date(date(2015, 1, 15))])
        for ccode, cname, duration, weight, difficulty in carreras:
            # Las asignaturas son de la carrera: diurna y nocturna comparten pénsum.
            subject_ids = []
            for level, names in enumerate(cat.CURRICULA[ccode], start=1):
                for pos, raw in enumerate(names):
                    clean = raw.lstrip("*")
                    sid = uid("subjects", si)
                    code = "%s%02d%d" % (ccode, level, pos + 1)
                    w.add("subjects", [sid, fid, code, dirt.name(clean),
                                       cat.credits_for(raw), dirt.date(date(2015, 1, 15))])
                    subject_ids.append({"id": sid, "level": level, "pos": pos,
                                        "credits": cat.credits_for(raw), "hard": raw.startswith("*")})
                    si += 1
            subjects[ccode] = subject_ids
            for letter, shift in cat.SHIFTS:
                pid = uid("programs", pi)
                programs.append({"id": pid, "index": pi, "carrera": ccode, "faculty_id": fid,
                                 "code": "%s-%s" % (ccode, letter), "name": cname, "shift": shift,
                                 "duration": duration, "weight": weight * (6 if shift == "diurna" else 4),
                                 "difficulty": difficulty})
                w.add("programs", [pid, fid, "%s-%s" % (ccode, letter), dirt.name(cname), "pregrado",
                                   "presencial", shift, duration, "true", dirt.date(date(2015, 1, 15))])
                for s in subject_ids:
                    w.add("program_curriculum", [uid("program_curriculum", ci), pid, s["id"],
                                                 s["level"], "true", dirt.date(date(2015, 1, 15))])
                    ci += 1
                pi += 1
        fi += 1
    return faculties, programs, subjects


# --------------------------------------------------------------------------
# Personas
# --------------------------------------------------------------------------

class People:
    """Perfiles, cuentas y roles. Lleva la cuenta de cédulas y correos."""

    def __init__(self, w, dirt, rng):
        self.w, self.dirt, self.rng = w, dirt, rng
        self.n_profile = self.n_user = self.n_role = 0
        self.emails = {}
        self.recent = []
        self.protected = []

    def person(self, born_from, born_to, personal_email=None):
        rng = self.rng
        female = rng.random() < 0.52
        given = rng.choice(cat.FEMALE_NAMES if female else cat.MALE_NAMES)
        if rng.random() < 0.35:
            given += " " + rng.choice(cat.FEMALE_NAMES if female else cat.MALE_NAMES)
        first, second = rng.choice(cat.SURNAMES), rng.choice(cat.SURNAMES)
        birth = date(rng.randint(born_from, born_to), rng.randint(1, 12), rng.randint(1, 28))
        protected = personal_email is not None
        # ~0,5 % de cédulas repetidas: el clásico de una base sin unicidad real.
        if not protected and self.recent and self.dirt.enabled and rng.random() < 0.005:
            document = rng.choice(self.recent)
            self.dirt.note("cedula_duplicada")
        else:
            document = str(1000000000 + self.n_profile * 7 + rng.randint(0, 6))
            self.recent.append(document)
            if len(self.recent) > 500:
                self.recent.pop(0)
        phone = "3%s" % rng.randint(10000000, 99999999)

        profile_id = uid("profiles", self.n_profile)
        base = "%s.%s" % (_slug(given.split()[0]), _slug(first))
        count = self.emails.get(base, 0) + 1
        self.emails[base] = count
        email = "%s%d@%s" % (base, count, DOMAIN)

        if protected:
            row = [profile_id, given, first, second, "CC", document, birth.isoformat(),
                   "F" if female else "M", phone, personal_email, birth.isoformat()]
            self.protected.append({"profile_id": profile_id, "email": email})
        else:
            row = [profile_id, self.dirt.name(given), self.dirt.name(first),
                   self.dirt.optional(self.dirt.name(second)), "CC", document,
                   self.dirt.date(birth), "F" if female else "M",
                   self.dirt.phone(phone), "", self.dirt.date(birth)]
        self.w.add("profiles", row)
        self.n_profile += 1

        user_id = uid("users", self.n_user)
        self.w.add("users", [user_id, profile_id,
                             email if protected else self.dirt.email(email),
                             "activo", self.dirt.optional(""), self.dirt.date(birth)])
        self.n_user += 1
        return profile_id, user_id, given, first, second

    def role(self, user_id, role, faculty_id=None, program_id=None, since=None):
        self.w.add("role_assignments", [uid("role_assignments", self.n_role), user_id, role,
                                        faculty_id or "", program_id or "",
                                        self.dirt.date(since or date(2020, 1, 15)),
                                        self.dirt.optional(""),
                                        self.dirt.date(since or date(2020, 1, 15))])
        self.n_role += 1


def _slug(text):
    import unicodedata
    out = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return "".join(c for c in out if c.isalnum())


def build_staff(w, dirt, people, faculties, programs, n_professors):
    """Decanos, directores y profesores. El primero de cada rama lleva el correo real."""
    by_faculty = {}
    for i, f in enumerate(faculties):
        pid, uid_, g, s1, s2 = people.person(1962, 1980, PERSONAL_EMAIL if i == 0 else None)
        people.role(uid_, "decano", faculty_id=f["id"], since=date(2021, 1, 15))
    for i, p in enumerate(programs):
        pid, uid_, g, s1, s2 = people.person(1968, 1988, PERSONAL_EMAIL if i == 0 else None)
        people.role(uid_, "director", faculty_id=p["faculty_id"], program_id=p["id"], since=date(2022, 1, 15))

    weights = {}
    for p in programs:
        weights[p["faculty_id"]] = weights.get(p["faculty_id"], 0) + p["weight"]
    total = float(sum(weights.values()))
    n = 0
    for i, f in enumerate(faculties):
        share = max(12, int(round(n_professors * weights.get(f["id"], 0) / total)))
        bucket = []
        for k in range(share):
            personal = PERSONAL_EMAIL if (i == 0 and k == 0) else None
            pid, uid_, g, s1, s2 = people.person(1965, 1995, personal)
            prof_id = uid("professors", n)
            hired = date(people.rng.randint(2008, 2025), people.rng.randint(1, 12), people.rng.randint(1, 28))
            degree = people.rng.choice(["maestria"] * 5 + ["especializacion"] * 3 + ["doctorado"] * 2 + ["pregrado"])
            w.add("professors", [prof_id, pid, f["id"],
                                 people.rng.choice(["planta"] * 6 + ["catedra"] * 4),
                                 degree, dirt.date(hired), "true", dirt.date(hired)])
            people.role(uid_, "profesor", faculty_id=f["id"], since=hired)
            bucket.append(prof_id)
            n += 1
        by_faculty[f["id"]] = bucket
    return by_faculty, n


def simulate(programs, n_students, n_periods, rng):
    """Fase 1: trayectoria de cada estudiante. Solo guarda lo compacto."""
    weights = [p["weight"] for p in programs]
    total = float(sum(weights))
    cum, acc = [], 0.0
    for x in weights:
        acc += x / total
        cum.append(acc)

    # Las cohortes recientes son algo mayores: la universidad crece.
    entry_w = [1.0 + 0.045 * i for i in range(n_periods)]
    etot = sum(entry_w)
    ecum, acc = [], 0.0
    for x in entry_w:
        acc += x / etot
        ecum.append(acc)

    counts = {}
    trajectories = []
    for i in range(n_students):
        r = rng.random()
        pi = next(k for k, c in enumerate(cum) if r <= c)
        program = programs[pi]
        r = rng.random()
        entry = next(k for k, c in enumerate(ecum) if r <= c)
        ability = clamp(rng.gauss(0.56, 0.17), 0.05, 0.98)
        duration = program["duration"]

        traj, level, p = [], 1, entry
        while p < n_periods:
            if rng.random() < 0.035:                       # aplazamiento
                traj.append((p, level, "aplazado", -1))
                p += 1
                continue
            key = (pi, p, level)
            pos = counts.get(key, 0)
            counts[key] = pos + 1
            graduating = level >= duration
            traj.append((p, level, "graduado" if graduating else "activo", pos))
            if graduating:
                break
            risk = 0.085 * (1.0 - ability) + (0.05 if level <= 2 else 0.0)
            if rng.random() < risk:
                if p + 1 < n_periods:
                    traj.append((p + 1, level, "retirado", -1))
                break
            if rng.random() < 0.80 + 0.18 * ability:        # avanza de semestre
                level += 1
            p += 1
        trajectories.append((pi, ability, entry, traj))
    return trajectories, counts


def build_sections(w, dirt, programs, subjects, periods, counts, profs_by_faculty, rng):
    """Secciones, horarios y evaluaciones. Sin choques de estudiante ni de profesor."""
    bases, n_sec, n_sched, n_assess, rooms, busy = {}, 0, 0, 0, {}, set()
    for (pi, period_idx, level), count in sorted(counts.items()):
        program = programs[pi]
        groups = int(math.ceil(count / float(SECTION_CAPACITY)))
        period = periods[period_idx]
        bases[(pi, period_idx, level)] = (n_sec, groups)
        pool = profs_by_faculty[program["faculty_id"]]
        level_subjects = [s for s in subjects[program["carrera"]] if s["level"] == level]
        for pos, subject in enumerate(level_subjects):
            for g in range(groups):
                sid = uid("course_sections", n_sec)
                pair, block = sch.slot_for(program["shift"], pos, g)
                prof = ""
                for attempt in range(len(pool)):
                    cand = pool[(n_sec * 7 + attempt) % len(pool)]
                    if (cand, period_idx, pair, block) not in busy:
                        busy.add((cand, period_idx, pair, block))
                        prof = cand
                        break
                w.add("course_sections", [sid, subject["id"], period["id"], program["id"], prof,
                                          chr(65 + g % 26), SECTION_CAPACITY, dirt.date(period["starts"])])
                rk = (period_idx, pair, block)
                for weekday in pair:
                    rooms[rk] = rooms.get(rk, 0) + 1
                    w.add("section_schedules", [uid("section_schedules", n_sched), sid, weekday,
                                                block[0], block[1], sch.classroom(rooms[rk]),
                                                dirt.date(period["starts"])])
                    n_sched += 1
                for name, weight, week in ASSESSMENTS:
                    due = period["starts"] + timedelta(weeks=week)
                    w.add("assessments", [uid("assessments", n_assess), sid, name, weight,
                                          dirt.date(due), dirt.date(period["starts"])])
                    n_assess += 1
                n_sec += 1
    return bases, n_sec


def write_tuition(w, dirt, programs, periods):
    n = 0
    for p in programs:
        base = cat.TUITION_CARIBBEAN_2026[p["carrera"]]
        for period in periods:
            factor = (1.0 - cat.YEARLY_TUITION_INCREASE) ** (LAST_YEAR - int(period["code"][:4]))
            w.add("tuition_fees", [uid("tuition_fees", n), p["id"], period["id"],
                                   dirt.decimal(money(base * factor)), dirt.date(period["starts"])])
            n += 1


def stream_students(w, dirt, people, programs, subjects, periods, trajectories, bases, rng):
    """Fase 2: cada estudiante se escribe y se descarta. La memoria no crece."""
    n_stu = n_enr = n_grade = n_att = n_rec = n_charge = n_pay = 0
    orphans = {"enrollments": 0, "grades": 0}
    first_student = True

    for pi, ability, entry, traj in trajectories:
        program = programs[pi]
        personal = PERSONAL_EMAIL if first_student else None
        profile_id, user_id, _, _, _ = people.person(1995, 2008, personal)
        student_id = uid("students", n_stu)
        entry_period = periods[entry]
        final_state = traj[-1][2] if traj else "activo"
        w.add("students", [student_id, profile_id, program["id"],
                           "%s%s%04d" % (entry_period["code"].replace("-", ""), program["carrera"], n_stu % 10000),
                           entry_period["id"], traj[-1][1] if traj else 1,
                           final_state, dirt.date(entry_period["starts"])])
        people.role(user_id, "estudiante", faculty_id=program["faculty_id"],
                    program_id=program["id"], since=entry_period["starts"])
        n_stu += 1
        first_student = False

        for period_idx, level, status, pos in traj:
            period = periods[period_idx]
            closed = period["ends"] < AS_OF
            limit = min(AS_OF, period["ends"]) + timedelta(days=1)
            attempted = passed_credits = 0
            graded_points, graded_credits = 0.0, 0

            if pos >= 0:
                base, groups = bases[(pi, period_idx, level)]
                group = pos // SECTION_CAPACITY
                level_subjects = [s for s in subjects[program["carrera"]] if s["level"] == level]
                att_rows, grade_rows = [], []
                for spos, subject in enumerate(level_subjects):
                    serial = base + spos * groups + group
                    section_id = uid("course_sections", serial)
                    pair, block = sch.slot_for(program["shift"], spos, group)
                    enrollment_id = uid("enrollments", n_enr)
                    mean = 1.5 + 3.4 * ability - (0.35 if subject["hard"] else 0.0) - program["difficulty"]
                    weighted, total_w = 0.0, 0
                    for j, (name, weight, week) in enumerate(ASSESSMENTS):
                        due = period["starts"] + timedelta(weeks=week)
                        if due >= AS_OF:
                            continue
                        score = clamp(rng.gauss(mean, 0.55), 0.0, 5.0)
                        target_enr = enrollment_id
                        if dirt.enabled and rng.random() < 0.00004:
                            target_enr = uid("huerfano", n_grade)   # FK a una matrícula inexistente
                            orphans["grades"] += 1
                        grade_rows.append([uid("grades", n_grade), uid("assessments", serial * 3 + j),
                                           target_enr, dirt.decimal(round(score, 2)),
                                           dirt.date(due)])
                        n_grade += 1
                        weighted += score * weight
                        total_w += weight
                    final = round(weighted / total_w, 2) if closed and total_w == 100 else None
                    attempted += subject["credits"]
                    if final is not None:
                        graded_points += final * subject["credits"]
                        graded_credits += subject["credits"]
                        if final >= 3.0:
                            passed_credits += subject["credits"]
                    target_sec = section_id
                    if dirt.enabled and rng.random() < 0.0002:
                        target_sec = uid("huerfano", n_enr)          # FK a una sección inexistente
                        orphans["enrollments"] += 1
                    w.add("enrollments", [enrollment_id, target_sec, student_id, "inscrito",
                                          dirt.decimal(final) if final is not None else dirt.optional(""),
                                          ("true" if final >= 3.0 else "false") if final is not None else dirt.optional(""),
                                          dirt.date(period["starts"])])
                    n_enr += 1
                    present = 0.70 + 0.27 * ability
                    for day in sch.session_dates(period["starts"], pair, WEEKS, limit):
                        roll = rng.random()
                        st = ("presente" if roll < present else "tarde" if roll < present + 0.05
                              else "justificada" if roll < present + 0.08 else "ausente")
                        att_rows.append([uid("attendance", n_att), section_id, enrollment_id,
                                         dirt.date(day), st, dirt.date(day)])
                        n_att += 1
                w.extend("grades", grade_rows)
                w.extend("attendance", att_rows)

                gross = money(cat.TUITION_CARIBBEAN_2026[program["carrera"]] *
                              (1.0 - cat.YEARLY_TUITION_INCREASE) ** (LAST_YEAR - int(period["code"][:4])))
                discount = money(gross * rng.choice([0.0] * 7 + [0.10, 0.20, 0.35, 0.50]))
                charge_id = uid("student_charges", n_charge)
                paid = rng.random() < (0.97 if closed else 0.82)
                w.add("student_charges", [charge_id, student_id, period["id"], "matricula",
                                          dirt.decimal(gross), dirt.decimal(discount),
                                          dirt.decimal(gross - discount),
                                          dirt.date(period["starts"] - timedelta(days=10)),
                                          "pagado" if paid else rng.choice(["pendiente", "parcial"]),
                                          dirt.date(period["starts"] - timedelta(days=20))])
                n_charge += 1
                if paid:
                    installments = rng.choice([1, 1, 1, 2, 2, 3])
                    net = gross - discount
                    for k in range(installments):
                        amount = money(net / installments)
                        day = period["starts"] + timedelta(days=rng.randint(-15, 60))
                        w.add("payments", [uid("payments", n_pay), charge_id, dirt.decimal(amount),
                                           dirt.date(day),
                                           rng.choice(["transferencia", "tarjeta", "efectivo", "credito_educativo"]),
                                           dirt.date(day)])
                        n_pay += 1

            gpa = round(graded_points / graded_credits, 2) if graded_credits else None
            w.add("student_period_records", [uid("student_period_records", n_rec), student_id,
                                             periods[period_idx]["id"], program["id"], level, status,
                                             "true" if period_idx == entry else "false",
                                             dirt.decimal(gpa) if gpa is not None else dirt.optional(""),
                                             attempted, passed_credits, dirt.date(period["starts"])])
            n_rec += 1
    dirt.note("fk_huerfana_enrollments", orphans["enrollments"])
    dirt.note("fk_huerfana_grades", orphans["grades"])
    return n_stu


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(out_dir, n_students, seed, dirty=True, checksums=True, quiet=False):
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    rng = random.Random(seed)
    dirt = Dirt(random.Random(seed + 1), enabled=dirty)
    w = Writers(out_dir)
    t0 = time.time()

    periods = build_periods(w, dirt)
    faculties, programs, subjects = build_structure(w, dirt)
    people = People(w, dirt, rng)
    n_prof_target = max(40, int(n_students / 28.0))
    profs_by_faculty, n_prof = build_staff(w, dirt, people, faculties, programs, n_prof_target)
    write_tuition(w, dirt, programs, periods)
    trajectories, counts = simulate(programs, n_students, len(periods), rng)
    bases, n_sections = build_sections(w, dirt, programs, subjects, periods, counts, profs_by_faculty, rng)
    stream_students(w, dirt, people, programs, subjects, periods, trajectories, bases, rng)
    w.close()

    total = w.total_bytes()
    manifest = {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "universidad_destino": {"dominio": DOMAIN, "nota":
            "La universidad y el rector NO van en el archivo: ya existen. El export empieza en facultades."},
        "parametros": {"estudiantes": n_students, "semilla": seed, "periodos": len(periods),
                       "programas": len(programs), "profesores": n_prof, "secciones": n_sections,
                       "sucio": dirty, "fecha_corte": AS_OF.isoformat()},
        "bytes_totales": total,
        "gb": round(total / float(1 << 30), 3),
        "filas_por_tabla": dict(w.rows),
        "filas_totales": sum(w.rows.values()),
        "defectos_inyectados": dict(sorted(dirt.counts.items())),
        "archivo_latin1": LATIN1_FILE,
        "filas_protegidas": {
            "correo": PERSONAL_EMAIL,
            "nota": "Un decano, un director, un profesor y un estudiante. Sin ensuciar, a propósito.",
            "profile_ids": [x["profile_id"] for x in people.protected],
            "emails_institucionales": [x["email"] for x in people.protected],
        },
        "segundos": round(time.time() - t0, 1),
    }
    if checksums:
        manifest["sha256"] = {n: sha256(os.path.join(out_dir, n + ".csv")) for n in TABLES}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    if not quiet:
        print("  %6d estudiantes -> %6.3f GB  (%5.1f s)" % (n_students, manifest["gb"], manifest["segundos"]))
    return manifest


def calibrate(target_bytes, seed, workdir):
    """Dos muestras y una recta: bytes = a + b*estudiantes."""
    import shutil
    pts = []
    for n in (300, 900):
        d = os.path.join(workdir, ".calib%d" % n)
        if os.path.isdir(d):
            shutil.rmtree(d)
        m = run(d, n, seed, checksums=False, quiet=True)
        pts.append((n, m["bytes_totales"]))
        print("  muestra %4d estudiantes -> %8.1f MB" % (n, m["bytes_totales"] / 1048576.0))
        shutil.rmtree(d)
    (n1, b1), (n2, b2) = pts
    slope = (b2 - b1) / float(n2 - n1)
    intercept = b1 - slope * n1
    n = int(round((target_bytes - intercept) / slope))
    print("  %.0f bytes/estudiante, base %.1f MB -> %d estudiantes" %
          (slope, intercept / 1048576.0, n))
    return n


def parse_size(text):
    t = text.strip().upper().replace(" ", "")
    for suffix, mult in (("GB", 1 << 30), ("MB", 1 << 20), ("G", 1 << 30), ("M", 1 << 20)):
        if t.endswith(suffix):
            return int(float(t[:-len(suffix)]) * mult)
    return int(t)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export heredado sintético de la CUL en CSV.")
    ap.add_argument("--out", default=os.path.expanduser("~/Documents/unihub-export-10gb"))
    ap.add_argument("--target-size", default=None, help="por ejemplo 10GB; calibra el número de estudiantes")
    ap.add_argument("--students", type=int, default=None)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--clean", action="store_true", help="datos limpios, sin la capa de suciedad")
    ap.add_argument("--no-checksums", action="store_true")
    a = ap.parse_args(argv)

    if not a.students and not a.target_size:
        a.target_size = "10GB"
    if not os.path.isdir(a.out):
        os.makedirs(a.out)
    n = a.students
    if n is None:
        print("Calibrando para %s..." % a.target_size)
        n = calibrate(parse_size(a.target_size), a.seed, a.out)
    print("Generando %d estudiantes en %s" % (n, a.out))
    m = run(a.out, n, a.seed, dirty=not a.clean, checksums=not a.no_checksums)
    print("Listo: %.3f GB, %d filas, %d tablas." % (m["gb"], m["filas_totales"], len(TABLES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
