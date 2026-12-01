#!/usr/bin/env python3
"""Valida el export completo sin cargarlo en memoria.

Los identificadores son deterministas: uid(tabla, n) para n en [0, filas). Eso
permite reconstruir el conjunto de claves válidas sin leer la tabla entera.
"""
from __future__ import annotations
import csv, json, os, sys, time
from collections import defaultdict
from generate import uid, TABLES

csv.field_size_limit(1 << 24)


def rows(d, name):
    enc = "latin-1" if name == "professors" else "utf-8"
    with open(os.path.join(d, name + ".csv"), encoding=enc, newline="") as f:
        r = csv.reader(f)
        next(r, None)
        for x in r:
            yield x


def main(d):
    m = json.load(open(os.path.join(d, "manifest.json")))
    counts = m["filas_por_tabla"]
    fails = []
    t0 = time.time()

    def ok(cond, msg):
        print(("  ok   " if cond else "  X    ") + msg)
        if not cond:
            fails.append(msg)

    print("1. Conteo de filas")
    bad = []
    for name, expected in counts.items():
        with open(os.path.join(d, name + ".csv"), "rb") as f:
            actual = sum(buf.count(b"\n") for buf in iter(lambda: f.read(8 << 20), b"")) - 1
        if actual != expected:
            bad.append("%s: %d != %d" % (name, actual, expected))
    ok(not bad, "las 20 tablas cuadran con el manifiesto" + ("; " + ", ".join(bad) if bad else ""))

    print("2. Integridad referencial")
    sec_ids = set(uid("course_sections", i) for i in range(counts["course_sections"]))
    stu_ids = set(uid("students", i) for i in range(counts["students"]))
    enr_ids = set(uid("enrollments", i) for i in range(counts["enrollments"]))
    chg_ids = set(uid("student_charges", i) for i in range(counts["student_charges"]))

    o_sec = o_stu = 0
    for r in rows(d, "enrollments"):
        if r[1] not in sec_ids:
            o_sec += 1
        if r[2] not in stu_ids:
            o_stu += 1
    ok(o_sec == m["defectos_inyectados"].get("fk_huerfana_enrollments", 0),
       "enrollments.section_id: %d huérfanas, %d declaradas" % (o_sec, m["defectos_inyectados"].get("fk_huerfana_enrollments", 0)))
    ok(o_stu == 0, "enrollments.student_id: sin huérfanas")

    o = sum(1 for r in rows(d, "grades") if r[2] not in enr_ids)
    ok(o == m["defectos_inyectados"].get("fk_huerfana_grades", 0),
       "grades.enrollment_id: %d huérfanas, %d declaradas" % (o, m["defectos_inyectados"].get("fk_huerfana_grades", 0)))

    o = sum(1 for r in rows(d, "payments") if r[1] not in chg_ids)
    ok(o == 0, "payments.charge_id: sin huérfanas")
    o = sum(1 for r in rows(d, "student_period_records") if r[1] not in stu_ids)
    ok(o == 0, "student_period_records.student_id: sin huérfanas")

    print("   (recorriendo attendance, 62,5 M filas...)")
    o = n = 0
    for r in rows(d, "attendance"):
        n += 1
        if r[2] not in enr_ids:
            o += 1
    ok(o == 0 and n == counts["attendance"], "attendance.enrollment_id: sin huérfanas (%d filas)" % n)
    del enr_ids, chg_ids

    print("3. Horarios")
    slots = defaultdict(list)
    for r in rows(d, "section_schedules"):
        slots[r[1]].append((r[2], r[3]))
    ok(all(len(v) == 2 for v in slots.values()), "cada sección tiene exactamente 2 sesiones semanales")
    sec = {}
    for r in rows(d, "course_sections"):
        sec[r[0]] = (r[2], r[4])                      # period_id, professor_id
    busy, clash = set(), 0
    for sid, (period, prof) in sec.items():
        if not prof:
            continue
        for sl in slots.get(sid, ()):
            k = (prof, period) + sl
            if k in busy:
                clash += 1
            busy.add(k)
    ok(clash == 0, "ningún profesor con dos clases a la misma hora (%d choques)" % clash)
    del busy

    busy, clash = set(), 0
    for r in rows(d, "enrollments"):
        s = sec.get(r[1])
        if not s:
            continue
        for sl in slots.get(r[1], ()):
            k = (r[2], s[0]) + sl
            if k in busy:
                clash += 1
            busy.add(k)
    ok(clash == 0, "ningún estudiante con dos clases a la misma hora (%d choques)" % clash)
    del busy, slots, sec

    print("4. Jornadas y correo personal")
    shifts = defaultdict(int)
    for r in rows(d, "programs"):
        shifts[r[6]] += 1
    ok(shifts["diurna"] == shifts["nocturna"] == 10, "10 programas diurnos y 10 nocturnos")

    target = m["filas_protegidas"]["correo"]
    hits, blank = [], 0
    for r in rows(d, "profiles"):
        if r[9] == target:
            hits.append(r)
        elif r[9] == "":
            blank += 1
    ok(len(hits) == 4, "exactamente 4 perfiles con %s" % target)
    ok(blank == counts["profiles"] - 4, "las otras %d filas tienen correo_personal vacío" % blank)
    ok(all(r[1] == r[1].strip() and not r[1].isupper() for r in hits),
       "las 4 filas protegidas salieron sin ensuciar")
    ok(set(r[0] for r in hits) == set(m["filas_protegidas"]["profile_ids"]),
       "coinciden con los profile_id del manifiesto")

    print("5. Métricas")
    states, gpas, n = defaultdict(int), 0.0, 0
    for r in rows(d, "student_period_records"):
        states[r[5]] += 1
        v = r[7]
        if v not in ("", "N/A", "-", "NULL", "n/a", "SIN DATO"):
            gpas += float(v.replace(",", ".")); n += 1
    avg = gpas / n if n else 0
    tot = float(sum(states.values()))
    ok(2.8 <= avg <= 4.3, "promedio institucional %.2f/5,0" % avg)
    ok(1.0 <= states["retirado"] / tot * 100 <= 15.0,
       "deserción %.1f%%" % (states["retirado"] / tot * 100))
    print("  info estados: %s" % dict(states))

    print("\n%s  (%.0f s)" % ("TODO EN ORDEN." if not fails else "FALLOS: %d" % len(fails), time.time() - t0))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Documents/unihub-export-10gb")))
