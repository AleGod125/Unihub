"""Synthetic institutional catalogue: faculties, programs and their pénsum.

Subject names follow typical Colombian undergraduate curricula; three subjects
per semester keep the dataset readable while exercising every relation.
Tuition values per semester (COP, 2026) come from public tuition research,
see docs/infraestructura/datos-sinteticos.md.
"""
from __future__ import annotations

# (faculty code, faculty name, [programs])
# program: (code, name, duration_semesters, weight for student distribution, difficulty)
FACULTIES = [
    (
        "ING",
        "Facultad de Ingeniería",
        [
            ("SIS", "Ingeniería de Sistemas", 10, 70, 0.10),
            ("IND", "Ingeniería Industrial", 10, 55, 0.05),
            ("CIV", "Ingeniería Civil", 10, 40, 0.12),
        ],
    ),
    (
        "SAL",
        "Facultad de Ciencias de la Salud",
        [
            ("MED", "Medicina", 12, 45, 0.15),
            ("ENF", "Enfermería", 8, 45, 0.04),
            ("PSI", "Psicología", 10, 55, 0.0),
        ],
    ),
    (
        "CEA",
        "Facultad de Ciencias Económicas y Administrativas",
        [
            ("ADM", "Administración de Empresas", 9, 60, -0.04),
            ("CON", "Contaduría Pública", 9, 45, 0.02),
        ],
    ),
    ("DER", "Facultad de Derecho y Ciencias Políticas", [("DER", "Derecho", 10, 60, 0.03)]),
    ("EDU", "Facultad de Educación", [("LEI", "Licenciatura en Educación Infantil", 8, 25, -0.06)]),
]

# Three subjects per semester. Harder subjects are marked with "*".
CURRICULA: dict[str, list[list[str]]] = {
    "SIS": [
        ["*Cálculo Diferencial", "Algoritmos y Programación", "Introducción a la Ingeniería de Sistemas"],
        ["*Cálculo Integral", "Programación Orientada a Objetos", "Álgebra Lineal"],
        ["*Cálculo Multivariable", "Estructuras de Datos", "Física Mecánica"],
        ["Bases de Datos", "Matemáticas Discretas", "Física Eléctrica"],
        ["Arquitectura de Computadores", "Ingeniería de Software I", "*Probabilidad y Estadística"],
        ["Sistemas Operativos", "Ingeniería de Software II", "Desarrollo Web"],
        ["Redes de Computadores", "Análisis y Diseño de Algoritmos", "Gestión de Proyectos de Software"],
        ["Seguridad Informática", "Inteligencia Artificial", "Computación en la Nube"],
        ["Arquitectura de Software", "Ética Profesional", "Electiva Profesional I"],
        ["Trabajo de Grado", "Electiva Profesional II", "Práctica Empresarial"],
    ],
    "IND": [
        ["*Cálculo Diferencial", "Introducción a la Ingeniería Industrial", "Dibujo Técnico"],
        ["*Cálculo Integral", "Álgebra Lineal", "Química General"],
        ["Física Mecánica", "*Probabilidad", "Contabilidad General"],
        ["Estadística Inferencial", "Procesos Industriales", "Física Eléctrica"],
        ["*Investigación de Operaciones I", "Ingeniería de Métodos", "Economía"],
        ["Investigación de Operaciones II", "Control de la Calidad", "Costos Industriales"],
        ["Logística y Cadena de Suministro", "Planeación de la Producción", "Ergonomía"],
        ["Simulación de Sistemas", "Gestión de la Calidad", "Formulación de Proyectos"],
        ["Seguridad y Salud en el Trabajo", "Gerencia de Operaciones", "Electiva Profesional"],
        ["Trabajo de Grado", "Ética Profesional", "Práctica Empresarial"],
    ],
    "CIV": [
        ["*Cálculo Diferencial", "Introducción a la Ingeniería Civil", "Dibujo de Ingeniería"],
        ["*Cálculo Integral", "Álgebra Lineal", "Geología para Ingenieros"],
        ["Física Mecánica", "*Estática", "Topografía"],
        ["*Resistencia de Materiales", "Ecuaciones Diferenciales", "Materiales de Construcción"],
        ["*Análisis Estructural I", "Mecánica de Fluidos", "Probabilidad y Estadística"],
        ["Análisis Estructural II", "Hidráulica", "Mecánica de Suelos"],
        ["Concreto Reforzado I", "Hidrología", "Fundaciones"],
        ["Concreto Reforzado II", "Diseño de Vías", "Acueductos y Alcantarillados"],
        ["Estructuras Metálicas", "Gestión de Proyectos de Construcción", "Electiva Profesional"],
        ["Trabajo de Grado", "Ética Profesional", "Práctica Profesional"],
    ],
    "MED": [
        ["*Biología Celular", "Química General", "Introducción a la Medicina"],
        ["*Anatomía I", "Bioquímica", "Histología"],
        ["*Anatomía II", "Fisiología I", "Embriología"],
        ["Fisiología II", "Microbiología", "Salud Pública"],
        ["*Farmacología", "Patología General", "Inmunología"],
        ["Semiología", "Parasitología", "Epidemiología"],
        ["*Medicina Interna I", "Psiquiatría", "Radiología"],
        ["Medicina Interna II", "Pediatría", "Dermatología"],
        ["Cirugía General", "Ginecología y Obstetricia", "Ortopedia"],
        ["Neurología", "Medicina Familiar", "Urgencias"],
        ["Internado I", "Ética Médica", "Medicina Legal"],
        ["Internado II", "Investigación Clínica", "Trabajo de Grado"],
    ],
    "ENF": [
        ["Fundamentos de Enfermería", "Biología", "Química para Ciencias de la Salud"],
        ["*Anatomía y Fisiología", "Bioquímica", "Psicología del Desarrollo"],
        ["*Farmacología", "Microbiología", "Enfermería en Salud Pública"],
        ["Cuidado del Adulto I", "Nutrición y Dietética", "Epidemiología"],
        ["Cuidado del Adulto II", "Enfermería Materno Perinatal", "Bioestadística"],
        ["Cuidado del Niño y el Adolescente", "Salud Mental", "Gestión de Servicios de Salud"],
        ["Cuidado Crítico", "Investigación en Enfermería", "Enfermería Comunitaria"],
        ["Práctica Integral", "Ética y Legislación en Salud", "Trabajo de Grado"],
    ],
    "PSI": [
        ["Introducción a la Psicología", "Biología del Comportamiento", "Lectura y Escritura Académica"],
        ["Procesos Psicológicos Básicos", "*Neuropsicología", "Historia de la Psicología"],
        ["Psicología del Desarrollo I", "*Estadística Descriptiva", "Teorías de la Personalidad"],
        ["Psicología del Desarrollo II", "Estadística Inferencial", "Psicología Social"],
        ["*Psicometría", "Psicopatología I", "Métodos de Investigación"],
        ["Evaluación Psicológica", "Psicopatología II", "Psicología Organizacional"],
        ["Psicología Clínica", "Psicología Educativa", "Psicología Comunitaria"],
        ["Intervención Clínica", "Gestión del Talento Humano", "Psicología Jurídica"],
        ["Práctica Profesional I", "Ética Profesional", "Electiva Profesional"],
        ["Práctica Profesional II", "Trabajo de Grado", "Seminario de Investigación"],
    ],
    "ADM": [
        ["Fundamentos de Administración", "Matemáticas Básicas", "Comunicación Oral y Escrita"],
        ["Teoría Organizacional", "*Matemáticas Financieras", "Contabilidad General"],
        ["Microeconomía", "Estadística Descriptiva", "Derecho Comercial"],
        ["Macroeconomía", "*Costos y Presupuestos", "Gestión del Talento Humano"],
        ["Mercadeo", "Finanzas Corporativas", "Investigación de Mercados"],
        ["Gestión de Operaciones", "Comercio Internacional", "Emprendimiento"],
        ["Gerencia Estratégica", "Formulación y Evaluación de Proyectos", "Negociación"],
        ["Responsabilidad Social Empresarial", "Gerencia Financiera", "Electiva Profesional"],
        ["Trabajo de Grado", "Ética Empresarial", "Práctica Empresarial"],
    ],
    "CON": [
        ["Contabilidad Básica", "Matemáticas Básicas", "Fundamentos de Administración"],
        ["Contabilidad Intermedia", "*Matemáticas Financieras", "Microeconomía"],
        ["Contabilidad de Costos", "Estadística", "Derecho Comercial"],
        ["*Normas Internacionales de Información Financiera", "Macroeconomía", "Derecho Laboral"],
        ["Tributaria I", "Presupuestos", "Sistemas de Información Contable"],
        ["Tributaria II", "Auditoría I", "Finanzas"],
        ["Auditoría II", "Revisoría Fiscal", "Contabilidad Pública"],
        ["Análisis Financiero", "Control Interno", "Electiva Profesional"],
        ["Trabajo de Grado", "Ética Profesional del Contador", "Práctica Profesional"],
    ],
    "DER": [
        ["Introducción al Derecho", "Teoría del Estado", "Lectura y Escritura Jurídica"],
        ["Derecho Romano", "Derecho Constitucional General", "Sociología Jurídica"],
        ["*Derecho Civil Personas", "Derecho Constitucional Colombiano", "Teoría General del Proceso"],
        ["*Derecho Civil Bienes", "Derecho Penal General", "Derecho Administrativo General"],
        ["Obligaciones", "Derecho Penal Especial", "Derecho Laboral Individual"],
        ["Contratos", "Procedimiento Civil", "Derecho Laboral Colectivo"],
        ["Derecho Comercial", "Procedimiento Penal", "Derecho de Familia"],
        ["Derecho Internacional Público", "Derecho Probatorio", "Consultorio Jurídico I"],
        ["Filosofía del Derecho", "Conciliación y Mecanismos Alternativos", "Consultorio Jurídico II"],
        ["Ética Profesional", "Seminario de Grado", "Judicatura"],
    ],
    "LEI": [
        ["Fundamentos de la Educación", "Desarrollo Infantil", "Lectura y Escritura Académica"],
        ["Pedagogía Infantil", "Psicología del Aprendizaje", "Expresión Artística"],
        ["Didáctica General", "Literatura Infantil", "Lúdica y Juego"],
        ["Didáctica de las Matemáticas", "Educación Inclusiva", "Práctica Pedagógica I"],
        ["Didáctica del Lenguaje", "Evaluación del Aprendizaje", "Práctica Pedagógica II"],
        ["Currículo y Planeación", "Tecnologías en Educación", "Práctica Pedagógica III"],
        ["Investigación Educativa", "Familia y Comunidad", "Práctica Pedagógica IV"],
        ["Trabajo de Grado", "Ética Docente", "Práctica Pedagógica V"],
    ],
}

# Tuition per semester for 2026 (COP): average of the private Colombian
# universities found for each program (first-semester price). Sources, data
# points and the regional alternative are in docs/infraestructura/datos-sinteticos.md.
TUITION_2026: dict[str, int] = {
    "SIS": 11_887_000,
    "IND": 11_523_000,
    "CIV": 13_663_000,
    "MED": 28_915_000,
    "ENF": 8_395_000,
    "PSI": 12_855_000,
    "ADM": 14_926_000,
    "CON": 5_724_000,
    "DER": 13_899_000,
    "LEI": 6_775_000,
}

# Fallback used only if a program has no researched value yet.
DEFAULT_TUITION_2026 = 6_000_000

# Approximate yearly tuition increase applied backwards from 2026.
YEARLY_TUITION_INCREASE = 0.065


def credits_for(name: str) -> int:
    lowered = name.lower()
    if "trabajo de grado" in lowered or "internado" in lowered or "práctica" in lowered or "judicatura" in lowered:
        return 6
    if "electiva" in lowered or "ética" in lowered or "seminario" in lowered:
        return 2
    return 3 if not name.startswith("*") else 4
