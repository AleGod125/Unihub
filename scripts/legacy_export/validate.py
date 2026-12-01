#!/usr/bin/env python3
"""Comprueba un export contra su manifiesto. Pensado para la corrida de humo."""
from __future__ import annotations

import csv, json, os, sys
from collections import defaultdict

csv.field_size_limit(1 << 24)


def load(d, name):
    with open(os.path.join(d, name + ".csv"), encoding="latin-1" if name == "professors" else "utf-8") as f:
        return list(csv.DictReader(f))


def main(d):
    m = json.load(open(os.path.join(d, "manifest.json")))
    fails, warns = [], []

    def check(ok, msg):
        (print("  ok   " + msg) if ok else fails.append(msg))

    # 1. conteos contra el manifiesto
    for name, expected in m["filas_por_tabla"].items():
        with open(os.path.join(d, name + ".csv"), "rb") as f:
            actual = sum(1 for _ in f) - 1
        if actual != expected:
            fails.append("%s: %d filas, el manifiesto dice %d" % (name, actual, expected))
    check(not fails, "conteos de las 20 tablas coinciden con el manifiesto")

    sections = {r["id"]: r for r in load(d, "course_sections")}
    enrollments = load(d, "enrollments")
    enr_ids = set(r["id"] for r in enrollments)
    students = {r["id"]: r for r in load(d, "students")}
    periods = {r["id"]: r for r in load(d, "academic_periods")}

    # 2. integridad referencial, descontando las huérfanas declaradas
    declared_e = m["defectos_inyectados"].get("fk_huerfana_enrollments", 0)
    bad = sum(1 for r in enrollments if r["section_id"] not in sections)
    check(bad == declared_e, "enrollments.section_id: %d huérfanas, %d declaradas" % (bad, declared_e))

    declared_g = m["defectos_inyectados"].get("fk_huerfana_grades", 0)
    bad = sum(1 for r in load(d, "grades") if r["enrollment_id"] not in enr_ids)
    check(bad == declared_g, "grades.enrollment_id: %d huérfanas, %d declaradas" % (bad, declared_g))

    bad = sum(1 for r in load(d, "attendance") if r["enrollment_id"] not in enr_ids)
    check(bad == 0, "attendance.enrollment_id: sin huérfanas")
    bad = sum(1 for r in enrollments if r["student_id"] not in students)
    check(bad == 0, "enrollments.student_id: sin huérfanas")

    # 3. choques de horario
    sched = load(d, "section_schedules")
    slot = {}
    for r in sched:
        slot.setdefault(r["section_id"], []).append((r["dia_semana"], r["hora_inicio"]))
    prof_busy, prof_clash = set(), 0
    for sid, s in sections.items():
        if not s["professor_id"]:
            continue
        for sl in slot.get(sid, []):
            key = (s["professor_id"], s["period_id"]) + sl
            if key in prof_busy:
                prof_clash += 1
            prof_busy.add(key)
    check(prof_clash == 0, "ningún profesor con dos clases a la misma hora (%d choques)" % prof_clash)

    stu_busy, stu_clash = set(), 0
    for r in enrollments:
        s = sections.get(r["section_id"])
        if not s:
            continue
        for sl in slot.get(r["section_id"], []):
            key = (r["student_id"], s["period_id"]) + sl
            if key in stu_busy:
                stu_clash += 1
            stu_busy.add(key)
    check(stu_clash == 0, "ningún estudiante con dos clases a la misma hora (%d choques)" % stu_clash)

    # 4. las cuatro filas protegidas
    profiles = load(d, "profiles")
    target = m["filas_protegidas"]["correo"]
    hits = [r for r in profiles if r["correo_personal"] == target]
    check(len(hits) == 4, "exactamente 4 perfiles con %s (hay %d)" % (target, len(hits)))
    clean = all(r["nombres"] == r["nombres"].strip() and not r["nombres"].isupper() for r in hits)
    check(clean, "las 4 filas protegidas salieron sin ensuciar")
    roles = defaultdict(int)
    ids = set(r["id"] for r in hits)
    users = {r["profile_id"]: r["id"] for r in load(d, "users")}
    uids = set(users[i] for i in ids if i in users)
    for r in load(d, "role_assignments"):
        if r["user_id"] in uids:
            roles[r["rol"]] += 1
    check(set(roles) == {"decano", "director", "profesor", "estudiante"},
          "una por rama: %s" % dict(roles))

    # 5. métricas plausibles
    recs = load(d, "student_period_records")
    gpas = [float(r["promedio_periodo"].replace(",", ".")) for r in recs
            if r["promedio_periodo"] not in ("", "N/A", "-", "NULL", "n/a", "SIN DATO")]
    avg = sum(gpas) / len(gpas) if gpas else 0
    check(2.8 <= avg <= 4.3, "promedio institucional %.2f/5,0 (plausible)" % avg)
    states = defaultdict(int)
    for r in recs:
        states[r["estado"]] += 1
    total = float(sum(states.values()))
    desert = states["retirado"] / total * 100
    check(1.0 <= desert <= 15.0, "deserción %.1f%% (plausible)" % desert)
    print("  info estados: %s" % dict(states))

    # 6. jornadas
    progs = load(d, "programs")
    shifts = defaultdict(int)
    for r in progs:
        shifts[r["jornada"]] += 1
    check(shifts["diurna"] == shifts["nocturna"] == 10, "10 programas diurnos y 10 nocturnos")
    night = [s for s in sections.values()
             if slot.get(s["id"]) and slot[s["id"]][0][1] >= "18:00"]
    check(len(night) > 0, "%d secciones en franja nocturna" % len(night))

    if fails:
        print("\nFALLOS (%d):" % len(fails))
        for f in fails:
            print("  X " + f)
        return 1
    print("\nTodo en orden.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/smoke"))
