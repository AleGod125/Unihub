"""Catálogo extendido para el export heredado.

Reutiliza el pénsum de `backend/app/seed/catalog.py` (3 asignaturas por
semestre) y lo lleva a 5, que es lo que tiene un plan de estudios colombiano
real (~45 asignaturas y ~150 créditos en 9 semestres).

Las tarifas son el promedio del Caribe, no el nacional que usa `seed-demo`.
El módulo base no se modifica: se importa.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[2] / "backend" / "app" / "seed"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"_seed_{name}", _BACKEND / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_base = _load("catalog")
_names = _load("names")

FEMALE_NAMES = _names.FEMALE_NAMES
MALE_NAMES = _names.MALE_NAMES
SURNAMES = _names.SURNAMES
credits_for = _base.credits_for
YEARLY_TUITION_INCREASE = _base.YEARLY_TUITION_INCREASE

# Facultades y carreras. La jornada no está aquí: cada carrera se despliega
# después en diurna y nocturna, con el mismo pénsum.
# (código, nombre, [(código carrera, nombre, semestres, peso, dificultad)])
FACULTIES = _base.FACULTIES

# Dos asignaturas más por semestre, en el mismo orden que CURRICULA.
EXTRA: dict[str, list[list[str]]] = {
    "SIS": [
        ["Lectura y Escritura Académica", "Fundamentos de Lógica"],
        ["Constitución y Democracia", "Inglés Técnico I"],
        ["Inglés Técnico II", "Electrónica Digital"],
        ["Métodos Numéricos", "Inglés Técnico III"],
        ["Sistemas Digitales", "Electiva Sociohumanística I"],
        ["Teoría de Lenguajes de Programación", "Electiva Sociohumanística II"],
        ["Bases de Datos Avanzadas", "Sistemas Distribuidos"],
        ["Minería de Datos", "Interacción Humano-Computador"],
        ["Gerencia de TI", "Seminario de Investigación"],
        ["Emprendimiento Digital", "Legislación Informática"],
    ],
    "IND": [
        ["Lectura y Escritura Académica", "Fundamentos de Economía"],
        ["Constitución y Democracia", "Inglés Técnico I"],
        ["Inglés Técnico II", "Materiales Industriales"],
        ["Ecuaciones Diferenciales", "Inglés Técnico III"],
        ["Diseño de Experimentos", "Electiva Sociohumanística I"],
        ["Administración de Inventarios", "Electiva Sociohumanística II"],
        ["Distribución de Planta", "Mantenimiento Industrial"],
        ["Automatización Industrial", "Gestión Ambiental"],
        ["Finanzas Corporativas", "Seminario de Investigación"],
        ["Emprendimiento", "Legislación Laboral"],
    ],
    "CIV": [
        ["Lectura y Escritura Académica", "Química General"],
        ["Constitución y Democracia", "Inglés Técnico I"],
        ["Inglés Técnico II", "Programación para Ingenieros"],
        ["Dinámica", "Inglés Técnico III"],
        ["Métodos Numéricos", "Electiva Sociohumanística I"],
        ["Geotecnia", "Electiva Sociohumanística II"],
        ["Pavimentos", "Ingeniería Sanitaria"],
        ["Costos y Presupuestos de Obra", "Impacto Ambiental"],
        ["Ingeniería Sísmica", "Seminario de Investigación"],
        ["Interventoría de Obras", "Legislación en Construcción"],
    ],
    "MED": [
        ["Lectura y Escritura Académica", "Física Médica"],
        ["Constitución y Democracia", "Inglés Médico I"],
        ["Inglés Médico II", "Genética Humana"],
        ["Bioestadística", "Inglés Médico III"],
        ["Fisiopatología", "Electiva Sociohumanística I"],
        ["Imagenología", "Electiva Sociohumanística II"],
        ["Nutrición Clínica", "Infectología"],
        ["Cardiología", "Neumología"],
        ["Anestesiología", "Urología"],
        ["Oftalmología", "Otorrinolaringología"],
        ["Geriatría", "Salud Ocupacional"],
        ["Administración en Salud", "Seminario de Investigación"],
    ],
    "ENF": [
        ["Lectura y Escritura Académica", "Antropología de la Salud"],
        ["Constitución y Democracia", "Inglés para la Salud I"],
        ["Inglés para la Salud II", "Semiología de Enfermería"],
        ["Bioética", "Electiva Sociohumanística I"],
        ["Enfermería Quirúrgica", "Electiva Sociohumanística II"],
        ["Cuidado del Adulto Mayor", "Farmacología Aplicada"],
        ["Urgencias y Desastres", "Seminario de Investigación"],
        ["Cuidado Paliativo", "Salud Ocupacional"],
    ],
    "PSI": [
        ["Lectura y Escritura Académica", "Antropología"],
        ["Constitución y Democracia", "Inglés I"],
        ["Inglés II", "Psicología del Aprendizaje"],
        ["Inglés III", "Psicología Cognitiva"],
        ["Electiva Sociohumanística I", "Psicología de la Salud"],
        ["Electiva Sociohumanística II", "Psicología del Deporte"],
        ["Terapia Cognitivo-Conductual", "Neurociencia Aplicada"],
        ["Psicofarmacología", "Orientación Vocacional"],
        ["Seminario de Investigación", "Psicología Familiar"],
        ["Emprendimiento", "Legislación en Psicología"],
    ],
    "ADM": [
        ["Introducción a la Economía", "Informática Empresarial"],
        ["Constitución y Democracia", "Inglés de Negocios I"],
        ["Inglés de Negocios II", "Métodos Cuantitativos"],
        ["Inglés de Negocios III", "Derecho Laboral"],
        ["Electiva Sociohumanística I", "Logística y Distribución"],
        ["Electiva Sociohumanística II", "Gerencia de la Calidad"],
        ["Sistemas de Información Gerencial", "Gestión del Cambio"],
        ["Gerencia de Mercadeo", "Seminario de Investigación"],
        ["Legislación Empresarial", "Gobierno Corporativo"],
    ],
    "CON": [
        ["Lectura y Escritura Académica", "Informática Contable"],
        ["Constitución y Democracia", "Inglés I"],
        ["Inglés II", "Contabilidad de Sociedades"],
        ["Inglés III", "Costos Estándar"],
        ["Electiva Sociohumanística I", "Contabilidad de Seguros"],
        ["Electiva Sociohumanística II", "Finanzas Públicas"],
        ["Normas de Aseguramiento de la Información", "Contabilidad Ambiental"],
        ["Gerencia Tributaria", "Seminario de Investigación"],
        ["Peritaje Contable", "Emprendimiento"],
    ],
    "DER": [
        ["Historia del Derecho", "Lógica Jurídica"],
        ["Economía Política", "Inglés Jurídico I"],
        ["Inglés Jurídico II", "Hermenéutica Jurídica"],
        ["Inglés Jurídico III", "Derecho Tributario"],
        ["Electiva Sociohumanística I", "Derecho Ambiental"],
        ["Electiva Sociohumanística II", "Derecho Procesal Administrativo"],
        ["Derecho Internacional Privado", "Títulos Valores"],
        ["Derecho de Seguros", "Criminología"],
        ["Derechos Humanos", "Seminario de Investigación"],
        ["Argumentación Jurídica", "Electiva Profesional"],
    ],
    "LEI": [
        ["Constitución y Democracia", "Historia de la Pedagogía"],
        ["Inglés I", "Sociología de la Educación"],
        ["Inglés II", "Desarrollo del Pensamiento Lógico"],
        ["Inglés III", "Educación Artística y Corporal"],
        ["Didáctica de las Ciencias Naturales", "Electiva Sociohumanística I"],
        ["Didáctica de las Ciencias Sociales", "Electiva Sociohumanística II"],
        ["Gestión Educativa", "Seminario de Investigación"],
        ["Legislación Educativa", "Emprendimiento Social"],
    ],
}

# Pénsum final: 5 asignaturas por semestre.
CURRICULA: dict[str, list[list[str]]] = {
    code: [base + extra for base, extra in zip(semesters, EXTRA[code])]
    for code, semesters in _base.CURRICULA.items()
}

# Promedio del Caribe 2026 (COP por semestre). Misma tarifa diurna y nocturna.
TUITION_CARIBBEAN_2026: dict[str, int] = {
    "SIS": 7_082_000,
    "IND": 7_681_000,
    "CIV": 9_405_000,
    "MED": 20_870_000,
    "ENF": 6_540_000,
    "PSI": 7_379_000,
    "ADM": 8_182_000,
    "CON": 5_017_000,
    "DER": 7_108_000,
    "LEI": 5_692_000,
}

SHIFTS = (("D", "diurna"), ("N", "nocturna"))
