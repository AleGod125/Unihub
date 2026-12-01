"""Bulk import of people from a spreadsheet: students, professors, deans and
program directors, in one go instead of filling forms one by one.

The rector never knows in advance what a university's export looks like —
column names and order vary — so the flow is upload → preview the detected
columns → map them to UniHub's fields → commit. Files arrive in chunks (the
browser slices them) so an upload of any size never has to hold more than one
chunk in memory, and parsing streams through the assembled file row by row
for the same reason.

Sessions live only on disk, under <instance>/bulk_imports/<session_id>/, so
the flow works unchanged whether one worker or several handle the requests.
"""
from __future__ import annotations

import csv
import json
import re
import unicodedata
import uuid
from datetime import date
from pathlib import Path

from flask import current_app
from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..core.errors import ApiError
from ..extensions import db
from ..models import Faculty, Profile, Professor, Program, RoleAssignment, Student, University, User
from ..schemas.requests import PROGRAM_LEVELS, PROGRAM_MODALITIES, PROGRAM_SHIFTS
from . import faculty_service
from . import program_service
from .institutional_email import create_user_with_institutional_email, normalize_email
from .periods import resolve_period

PREVIEW_ROWS = 20
MAX_ERRORS_REPORTED = 200
COMMIT_BATCH_SIZE = 500
AUTO = "__auto__"

DOCUMENT_TYPES = {"CC", "TI", "CE", "PA"}
GENDERS = {"F", "M", "X"}
STUDENT_STATUSES = {"activo", "retirado", "graduado", "aplazado"}
EMPLOYMENT_TYPES = {"planta", "catedra"}
ACADEMIC_DEGREES = {"pregrado", "especializacion", "maestria", "doctorado"}


def _field(key: str, label: str, *, required: bool = False, auto: bool = False, help: str | None = None) -> dict:
    return {"key": key, "label": label, "required": required, "auto": auto, "help": help}


ENTITY_FIELDS: dict[str, list[dict]] = {
    "facultades": [
        _field("faculty_name", "Nombre de la facultad", required=True),
    ],
    "programas": [
        _field("program_name", "Nombre del programa", required=True),
        _field("faculty", "Facultad", required=True, help="Nombre o código de la facultad a la que pertenece"),
        _field("level", "Nivel", help="tecnico, tecnologo, pregrado, especializacion, maestria o doctorado; por defecto pregrado"),
        _field("modality", "Modalidad", help="presencial, virtual o hibrida; por defecto presencial"),
        _field("shift", "Jornada", help="diurna, nocturna o mixta; por defecto diurna"),
        _field("duration_semesters", "Semestres", required=True),
    ],
    "estudiantes": [
        _field("given_names", "Nombres", required=True),
        _field("first_surname", "Primer apellido", required=True),
        _field("second_surname", "Segundo apellido"),
        _field("document_type", "Tipo de documento", help="CC, TI, CE o PA. Por defecto CC."),
        _field("document_number", "Número de documento", required=True),
        _field("birth_date", "Fecha de nacimiento", help="AAAA-MM-DD"),
        _field("gender", "Género", help="F, M o X"),
        _field("program", "Programa", required=True, help="Nombre o código del programa"),
        _field("entry_period", "Período de ingreso", help="Código del período; por defecto el vigente"),
        _field("current_level", "Semestre actual", help="Por defecto 1"),
        _field("status", "Estado", help="activo, retirado, graduado o aplazado; por defecto activo"),
        _field("email", "Correo institucional", auto=True, help="En automático, se genera"),
        _field("student_code", "Código de estudiante", auto=True, help="En automático, se genera"),
    ],
    "profesores": [
        _field("given_names", "Nombres", required=True),
        _field("first_surname", "Primer apellido", required=True),
        _field("second_surname", "Segundo apellido"),
        _field("document_type", "Tipo de documento", help="CC, TI, CE o PA. Por defecto CC."),
        _field("document_number", "Número de documento", required=True),
        _field("birth_date", "Fecha de nacimiento", help="AAAA-MM-DD"),
        _field("gender", "Género", help="F, M o X"),
        _field("faculty", "Facultad", required=True, help="Nombre o código de la facultad"),
        _field("employment", "Tipo de vinculación", help="planta o catedra; por defecto planta"),
        _field("academic_degree", "Grado académico", required=True, help="pregrado, especializacion, maestria o doctorado"),
        _field("hired_on", "Fecha de contratación", help="AAAA-MM-DD; por defecto hoy"),
        _field("email", "Correo institucional", auto=True, help="En automático, se genera"),
    ],
    "decanos": [
        _field("faculty", "Facultad", required=True, help="Nombre o código de la facultad"),
        _field("professor_document", "Documento del profesor", required=True, help="Debe existir ya como profesor"),
    ],
    "directores": [
        _field("program", "Programa", required=True, help="Nombre o código del programa"),
        _field("professor_document", "Documento del profesor", required=True, help="Debe existir ya como profesor"),
    ],
}

_SYNONYMS: dict[str, set[str]] = {
    "faculty_name": {"facultad", "nombrefacultad", "nombredelafacultad", "nombre"},
    "program_name": {"programa", "program", "nombreprograma", "nombredelprograma", "carrera", "nombre"},
    "level": {"nivel"},
    "modality": {"modalidad"},
    "shift": {"jornada"},
    "duration_semesters": {"semestres", "duracion", "duracionsemestres", "duracionensemestres"},
    "given_names": {"nombre", "nombres", "givennames", "firstname", "name"},
    "first_surname": {"apellido", "apellidos", "primerapellido", "apellido1", "lastname", "surname"},
    "second_surname": {"segundoapellido", "apellido2"},
    "document_type": {"tipodocumento", "tipodoc", "tipoid"},
    "document_number": {"documento", "numerodocumento", "cedula", "identificacion", "id", "doc", "nrodocumento"},
    "birth_date": {"fechanacimiento", "nacimiento", "birthdate", "fechanac"},
    "gender": {"genero", "sexo"},
    "program": {"programa", "carrera"},
    "faculty": {"facultad"},
    "entry_period": {"periodoingreso", "periodo", "periododeingreso"},
    "current_level": {"semestre", "nivel", "semestreactual", "nivelactual"},
    "status": {"estado"},
    "email": {"correo", "email", "correoinstitucional", "mail"},
    "student_code": {"codigo", "codigoestudiante", "matricula", "codestudiante"},
    "employment": {"tipovinculacion", "vinculacion", "contrato", "tipocontrato"},
    "academic_degree": {"gradoacademico", "titulo", "nivelacademico", "grado"},
    "hired_on": {"fechacontratacion", "fechaingreso", "contratado", "fechavinculacion"},
    "professor_document": {"documentoprofesor", "cedulaprofesor", "documento", "numerodocumento"},
}


def entity_fields(entity_type: str) -> list[dict]:
    if entity_type not in ENTITY_FIELDS:
        raise ApiError("invalid_entity", "Tipo de importación no reconocido.", 422)
    return ENTITY_FIELDS[entity_type]


def _normalize_header(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text or "")
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", plain.lower())


# --- Session storage (filesystem, so it survives across workers) -----------


def _root() -> Path:
    path = Path(current_app.instance_path) / "bulk_imports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _session_dir(session_id: str) -> Path:
    try:
        safe = str(uuid.UUID(session_id))
    except ValueError as err:
        raise ApiError("unknown_session", "Esa sesión de carga no existe o ya se cerró.", 404) from err
    path = _root() / safe
    if not path.is_dir():
        raise ApiError("unknown_session", "Esa sesión de carga no existe o ya se cerró.", 404)
    return path


def _manifest(path: Path) -> dict:
    return json.loads((path / "manifest.json").read_text())


def _write_manifest(path: Path, data: dict) -> None:
    (path / "manifest.json").write_text(json.dumps(data))


def create_session(entity_type: str) -> dict:
    entity_fields(entity_type)
    session_id = str(uuid.uuid4())
    path = _root() / session_id
    path.mkdir()
    _write_manifest(path, {"entityType": entity_type, "totalChunks": None, "dataFile": None})
    return {"sessionId": session_id, "fields": ENTITY_FIELDS[entity_type]}


def receive_chunk(session_id: str, index: int, total: int, blob: bytes) -> None:
    path = _session_dir(session_id)
    try:
        (path / f"chunk_{index:06d}.part").write_bytes(blob)
    except OSError as err:
        raise ApiError("storage_full", "No hay espacio suficiente en el servidor para recibir este archivo.", 507) from err
    manifest = _manifest(path)
    manifest["totalChunks"] = total
    _write_manifest(path, manifest)


def received_chunks(session_id: str) -> dict:
    """Which chunk indices already arrived, so an interrupted upload can resume instead of restarting."""
    path = _session_dir(session_id)
    indices = sorted(int(p.stem.split("_")[1]) for p in path.glob("chunk_*.part"))
    manifest = _manifest(path)
    return {"received": indices, "totalChunks": manifest.get("totalChunks")}


def _assembled_path(path: Path, filename: str) -> Path:
    ext = Path(filename).suffix.lower()
    if ext not in {".csv", ".xlsx"}:
        raise ApiError("unsupported_file", "Solo se aceptan archivos .csv o .xlsx.", 422)
    return path / f"data{ext}"


def finalize(session_id: str, filename: str) -> dict:
    path = _session_dir(session_id)
    manifest = _manifest(path)
    total = manifest.get("totalChunks")
    chunks = sorted(path.glob("chunk_*.part"))
    if not total or len(chunks) != total:
        raise ApiError(
            "incomplete_upload", f"Se recibieron {len(chunks)} de {total or '?'} partes del archivo.", 422
        )
    target = _assembled_path(path, filename)
    with target.open("wb") as out:
        for chunk in chunks:
            out.write(chunk.read_bytes())
            chunk.unlink()
    manifest["dataFile"] = target.name
    _write_manifest(path, manifest)

    headers, preview = _preview(target)
    entity_type = manifest["entityType"]
    return {
        "headers": headers,
        "preview": preview,
        "fields": ENTITY_FIELDS[entity_type],
        "suggestedMapping": _suggest_mapping(entity_type, headers),
    }


def discard(session_id: str) -> None:
    path = _session_dir(session_id)
    for child in path.iterdir():
        child.unlink()
    path.rmdir()


# --- Parsing -----------------------------------------------------------------


def _iter_csv_rows(target: Path):
    with target.open("r", encoding="utf-8-sig", newline="") as handle:
        yield from csv.reader(handle)


def _iter_xlsx_rows(target: Path):
    workbook = load_workbook(target, read_only=True, data_only=True)
    try:
        for row in workbook.active.iter_rows(values_only=True):
            yield ["" if cell is None else str(cell) for cell in row]
    finally:
        workbook.close()


def _rows(target: Path):
    return _iter_xlsx_rows(target) if target.suffix == ".xlsx" else _iter_csv_rows(target)


def _preview(target: Path) -> tuple[list[str], list[list[str]]]:
    rows = _rows(target)
    try:
        headers = [h.strip() for h in next(rows)]
    except StopIteration:
        raise ApiError("empty_file", "El archivo está vacío.", 422) from None
    preview = []
    for row in rows:
        if any((cell or "").strip() for cell in row):
            preview.append(list(row[: len(headers)]))
        if len(preview) >= PREVIEW_ROWS:
            break
    return headers, preview


def _suggest_mapping(entity_type: str, headers: list[str]) -> dict:
    normalized = {_normalize_header(h): h for h in headers}
    mapping = {}
    for field in ENTITY_FIELDS[entity_type]:
        key = field["key"]
        candidates = {_normalize_header(key)} | _SYNONYMS.get(key, set())
        mapping[key] = next((normalized[c] for c in candidates if c in normalized), None)
    return mapping


# --- Row-level helpers --------------------------------------------------------


def _get(row: dict, mapping: dict, key: str) -> str:
    column = mapping.get(key)
    if not column or column == AUTO:
        return ""
    return (row.get(column) or "").strip()


def _require(value: str, label: str) -> str:
    if not value:
        raise ApiError("missing_field", f"Falta «{label}».", 422)
    return value


def _find_faculty(university_id: uuid.UUID, text: str) -> Faculty:
    stmt = select(Faculty).where(Faculty.university_id == university_id)
    faculty = db.session.scalar(stmt.where(func.lower(Faculty.code) == text.lower()))
    if not faculty:
        faculty = db.session.scalar(stmt.where(func.lower(Faculty.name) == text.lower()))
    if not faculty:
        raise ApiError("unknown_faculty", f"No existe la facultad «{text}».", 422)
    return faculty


def _find_program(university_id: uuid.UUID, text: str) -> Program:
    stmt = select(Program).join(Faculty, Faculty.id == Program.faculty_id).where(Faculty.university_id == university_id)
    program = db.session.scalar(stmt.where(func.lower(Program.code) == text.lower()))
    if not program:
        program = db.session.scalar(stmt.where(func.lower(Program.name) == text.lower()))
    if not program:
        raise ApiError("unknown_program", f"No existe el programa «{text}».", 422)
    return program


def _find_professor(university_id: uuid.UUID, document_number: str) -> Professor:
    professor = db.session.scalar(
        select(Professor)
        .join(Profile, Profile.id == Professor.profile_id)
        .where(Profile.university_id == university_id, Profile.document_number == document_number)
    )
    if not professor:
        raise ApiError("unknown_professor", f"No existe un profesor con el documento «{document_number}».", 422)
    return professor


def _next_student_code(university_id: uuid.UUID, base: str) -> str:
    taken = set(
        db.session.scalars(
            select(Student.student_code).where(
                Student.university_id == university_id, Student.student_code.like(f"{base}%")
            )
        )
    )
    number = 1
    while f"{base}{number:03d}" in taken:
        number += 1
    return f"{base}{number:03d}"


def _create_person(university: University, row: dict, mapping: dict) -> Profile:
    given_names = _require(_get(row, mapping, "given_names"), "Nombres")
    first_surname = _require(_get(row, mapping, "first_surname"), "Primer apellido")
    second_surname = _get(row, mapping, "second_surname") or None
    document_type = (_get(row, mapping, "document_type") or "CC").upper()
    if document_type not in DOCUMENT_TYPES:
        raise ApiError("invalid_document_type", f"Tipo de documento inválido: «{document_type}».", 422)
    document_number = _require(_get(row, mapping, "document_number"), "Número de documento")
    birth_raw = _get(row, mapping, "birth_date")
    birth_date = None
    if birth_raw:
        try:
            birth_date = date.fromisoformat(birth_raw)
        except ValueError as err:
            raise ApiError("invalid_date", f"Fecha de nacimiento inválida: «{birth_raw}».", 422) from err
    gender = (_get(row, mapping, "gender") or "").upper() or None
    if gender and gender not in GENDERS:
        raise ApiError("invalid_gender", f"Género inválido: «{gender}».", 422)

    profile = Profile(
        university_id=university.id,
        given_names=given_names,
        first_surname=first_surname,
        second_surname=second_surname,
        document_type=document_type,
        document_number=document_number,
        birth_date=birth_date,
        gender=gender,
    )
    db.session.add(profile)
    db.session.flush()
    return profile


def _create_user(university: University, profile: Profile, row: dict, mapping: dict):
    raw_email = _get(row, mapping, "email")
    if raw_email:
        email = normalize_email(raw_email)
        if not email.endswith(f"@{university.email_domain}"):
            raise ApiError("invalid_email", f"El correo «{raw_email}» no pertenece al dominio institucional.", 422)
        user = User(university_id=university.id, profile_id=profile.id, email=email, status="pending")
        db.session.add(user)
        db.session.flush()
        return user
    return create_user_with_institutional_email(
        university, profile.id, profile.given_names, profile.first_surname, profile.second_surname
    )


def _commit_faculty(university: University, row: dict, mapping: dict) -> None:
    name = _require(_get(row, mapping, "faculty_name"), "Nombre de la facultad")
    faculty_service.create_faculty(university.id, name)


def _commit_program(university: University, row: dict, mapping: dict) -> None:
    name = _require(_get(row, mapping, "program_name"), "Nombre del programa")
    faculty = _find_faculty(university.id, _require(_get(row, mapping, "faculty"), "Facultad"))

    level = (_get(row, mapping, "level") or "pregrado").lower()
    if level not in PROGRAM_LEVELS:
        raise ApiError("invalid_level", f"Nivel inválido: «{level}».", 422)

    modality = (_get(row, mapping, "modality") or "presencial").lower()
    if modality not in PROGRAM_MODALITIES:
        raise ApiError("invalid_modality", f"Modalidad inválida: «{modality}».", 422)

    shift = (_get(row, mapping, "shift") or "diurna").lower()
    if shift not in PROGRAM_SHIFTS:
        raise ApiError("invalid_shift", f"Jornada inválida: «{shift}».", 422)

    duration_raw = _require(_get(row, mapping, "duration_semesters"), "Semestres")
    try:
        duration = int(duration_raw)
    except ValueError as err:
        raise ApiError("invalid_duration", f"Semestres inválido: «{duration_raw}».", 422) from err
    if duration < 1 or duration > 14:
        raise ApiError("invalid_duration", "Los semestres deben estar entre 1 y 14.", 422)

    program_service.create_program(faculty, name=name, level=level, modality=modality, shift=shift, duration_semesters=duration)


def _commit_student(university: University, row: dict, mapping: dict) -> None:
    profile = _create_person(university, row, mapping)
    user = _create_user(university, profile, row, mapping)

    program = _find_program(university.id, _require(_get(row, mapping, "program"), "Programa"))
    period = resolve_period(university.id, _get(row, mapping, "entry_period") or None)

    level_raw = _get(row, mapping, "current_level") or "1"
    try:
        current_level = int(level_raw)
    except ValueError as err:
        raise ApiError("invalid_level", f"Semestre inválido: «{level_raw}».", 422) from err

    status = (_get(row, mapping, "status") or "activo").lower()
    if status not in STUDENT_STATUSES:
        raise ApiError("invalid_status", f"Estado inválido: «{status}».", 422)

    student_code = _get(row, mapping, "student_code") or _next_student_code(university.id, f"{period.code}{program.code}")

    db.session.add(
        Student(
            university_id=university.id,
            profile_id=profile.id,
            program_id=program.id,
            student_code=student_code,
            entry_period_id=period.id,
            current_level=current_level,
            status=status,
        )
    )
    db.session.add(RoleAssignment(user_id=user.id, role="estudiante", university_id=university.id, starts_on=period.starts_on))
    db.session.flush()


def _commit_professor(university: University, row: dict, mapping: dict) -> None:
    profile = _create_person(university, row, mapping)
    user = _create_user(university, profile, row, mapping)

    faculty = _find_faculty(university.id, _require(_get(row, mapping, "faculty"), "Facultad"))

    employment = (_get(row, mapping, "employment") or "planta").lower()
    if employment not in EMPLOYMENT_TYPES:
        raise ApiError("invalid_employment", f"Tipo de vinculación inválido: «{employment}».", 422)

    degree = (_get(row, mapping, "academic_degree") or "").lower()
    if degree not in ACADEMIC_DEGREES:
        raise ApiError("invalid_degree", f"Grado académico inválido: «{degree}».", 422)

    hired_raw = _get(row, mapping, "hired_on")
    hired_on = date.today()
    if hired_raw:
        try:
            hired_on = date.fromisoformat(hired_raw)
        except ValueError as err:
            raise ApiError("invalid_date", f"Fecha de contratación inválida: «{hired_raw}».", 422) from err

    db.session.add(
        Professor(
            university_id=university.id,
            profile_id=profile.id,
            faculty_id=faculty.id,
            employment=employment,
            academic_degree=degree,
            hired_on=hired_on,
        )
    )
    db.session.add(RoleAssignment(user_id=user.id, role="profesor", university_id=university.id, starts_on=hired_on))
    db.session.flush()


def _commit_dean(university: University, row: dict, mapping: dict) -> None:
    faculty = _find_faculty(university.id, _require(_get(row, mapping, "faculty"), "Facultad"))
    document = _require(_get(row, mapping, "professor_document"), "Documento del profesor")
    professor = _find_professor(university.id, document)
    faculty_service.assign_dean(faculty, professor.id)


def _commit_director(university: University, row: dict, mapping: dict) -> None:
    program = _find_program(university.id, _require(_get(row, mapping, "program"), "Programa"))
    document = _require(_get(row, mapping, "professor_document"), "Documento del profesor")
    professor = _find_professor(university.id, document)
    program_service.assign_director(program, professor.id)


_COMMIT_HANDLERS = {
    "facultades": _commit_faculty,
    "programas": _commit_program,
    "estudiantes": _commit_student,
    "profesores": _commit_professor,
    "decanos": _commit_dean,
    "directores": _commit_director,
}


def commit(university_id: uuid.UUID, session_id: str, mapping: dict) -> dict:
    path = _session_dir(session_id)
    manifest = _manifest(path)
    entity_type = manifest["entityType"]
    data_file = manifest.get("dataFile")
    if not data_file:
        raise ApiError("not_finalized", "Primero sube y confirma el archivo.", 422)
    handler = _COMMIT_HANDLERS[entity_type]
    university = db.session.get(University, university_id)

    rows = _rows(path / data_file)
    headers = [h.strip() for h in next(rows)]
    created = 0
    failed = 0
    errors: list[dict] = []
    since_commit = 0
    for physical_row, raw in enumerate(rows, start=2):
        if not any((cell or "").strip() for cell in raw):
            continue
        record = dict(zip(headers, raw))
        try:
            with db.session.begin_nested():
                handler(university, record, mapping)
            created += 1
        except (ApiError, IntegrityError) as err:
            failed += 1
            message = err.message if isinstance(err, ApiError) else "Ese registro ya existe o rompe una regla de los datos."
            if len(errors) < MAX_ERRORS_REPORTED:
                errors.append({"row": physical_row, "message": message})
        except Exception:  # noqa: BLE001 - one bad row must never abort the whole import
            current_app.logger.exception("Fila %s de la importación masiva falló de forma inesperada", physical_row)
            failed += 1
            if len(errors) < MAX_ERRORS_REPORTED:
                errors.append({"row": physical_row, "message": "No se pudo procesar esta fila."})
        since_commit += 1
        if since_commit >= COMMIT_BATCH_SIZE:
            # Keeps a huge import from holding one giant transaction or growing
            # the identity map without bound.
            db.session.commit()
            db.session.expunge_all()
            university = db.session.get(University, university_id)
            since_commit = 0
    db.session.commit()
    discard(session_id)
    return {"created": created, "failed": failed, "errors": errors}
