"""Horarios: lo único que distingue la jornada diurna de la nocturna.

Una sección ocupa un par de días y un bloque horario. Las 5 asignaturas de un
mismo semestre caen en bloques distintos, así que ningún estudiante tiene dos
clases a la misma hora. El profesor tampoco: se lleva registro de lo ocupado.
"""
from __future__ import annotations

# 1=lunes … 6=sábado. Dos sesiones por semana.
DAY_PAIRS = ((1, 3), (2, 4), (5, 6))

# (hora inicio, hora fin). La nocturna cierra a las 23:00, como pidió el rector.
BLOCKS = {
    "diurna": (("06:00", "08:00"), ("08:00", "10:00"), ("10:00", "12:00"),
               ("13:00", "15:00"), ("15:00", "17:00")),
    "nocturna": (("18:00", "20:00"), ("20:00", "22:00"), ("22:00", "23:00")),
}

BUILDINGS = ("BL1", "BL2", "BL3", "BL4", "LAB", "AUD")


def slots(shift):
    """Todas las combinaciones (par de días, bloque) de una jornada."""
    return [(pair, block) for pair in DAY_PAIRS for block in BLOCKS[shift]]


def slot_for(shift, subject_index, group_index):
    """Ranura estable de una sección.

    El índice de la asignatura dentro del semestre fija el bloque, de modo que
    las 5 materias de un nivel nunca se cruzan. El grupo desplaza el par de
    días para repartir la carga entre lunes-miércoles, martes-jueves y
    viernes-sábado.
    """
    available = slots(shift)
    blocks = BLOCKS[shift]
    block = blocks[subject_index % len(blocks)]
    pair = DAY_PAIRS[(group_index + subject_index // len(blocks)) % len(DAY_PAIRS)]
    assert (pair, block) in available
    return pair, block


def classroom(counter):
    """Aula distinta para cada sección que comparte día y bloque."""
    building = BUILDINGS[counter % len(BUILDINGS)]
    index = counter // len(BUILDINGS)
    return "%s-%d%02d" % (building, index // 20 + 1, index % 20 + 1)


def session_dates(starts_on, pair, weeks, limit):
    """Fechas reales de clase: solo los días en que esa materia se dicta."""
    from datetime import timedelta
    out = []
    # starts_on cae en algún día de la semana; alineamos al lunes de esa semana.
    monday = starts_on - timedelta(days=starts_on.weekday())
    for week in range(weeks):
        for weekday in pair:
            day = monday + timedelta(weeks=week, days=weekday - 1)
            if day < starts_on or day >= limit:
                continue
            out.append(day)
    return out
