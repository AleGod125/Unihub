# API REST

- Base: **`/api/v1`** (prefijo `API_PREFIX="/api"` + versión). Registro de rutas en `backend/app/routes/__init__.py`.
- Formato: JSON en las dos direcciones, UTF-8 sin escapar tildes. Los campos de las respuestas van en `camelCase` y conservan el orden en que los arma el código (`app.json.sort_keys = False`), como en los ejemplos de este documento.
- Autenticación: cookie de sesión `unihub_session` (ver [seguridad-y-permisos.md](seguridad-y-permisos.md)). En `POST`, `PUT`, `PATCH` y `DELETE` con sesión, cabecera **`X-CSRF-Token`** con el valor de la cookie `unihub_csrf`.
- Identificadores: UUID. Un UUID mal formado en la ruta devuelve 404.

## Errores

Todas las respuestas de error tienen la misma forma:

```json
{ "error": { "code": "forbidden", "message": "Tu rol no tiene acceso a esta información." } }
```

Las de validación agregan `details`:

```json
{
  "error": {
    "code": "invalid_request",
    "message": "Revisa los datos enviados.",
    "details": { "fields": { "email": "Field required", "mail": "Extra inputs are not permitted" } }
  }
}
```

| HTTP | `code` | Cuándo |
| --- | --- | --- |
| 401 | `unauthorized` | Sin sesión válida en un endpoint protegido. |
| 401 | `invalid_credentials` | Correo o contraseña incorrectos (mensaje genérico). |
| 403 | `forbidden` | Falta el permiso, o el recurso está fuera del alcance del usuario. |
| 403 | `csrf_failed` | Petición que modifica sin `X-CSRF-Token` válido. |
| 404 | `not_found` | Recurso inexistente o de otra universidad; período `?period=` inexistente; ruta desconocida. |
| 409 | `duplicate_faculty`, `duplicate_subject`, `missing_account`, `already_active`, `email_allocation_failed` | Conflictos de datos. |
| 422 | `invalid_request` | Cuerpo o parámetros inválidos (pydantic). Los cuerpos **no admiten campos extra**. |
| 422 | `invalid_email`, `personal_email`, `unknown_domain`, `weak_password`, `invalid_level`, `invalid_subject`, `invalid_professor`, `invalid_name` | Reglas de negocio. |
| 400 | `activation_failed` | Activación rechazada (mensaje genérico). |
| 429 | `account_locked` | Cuenta bloqueada temporalmente por intentos fallidos. |
| 4xx/5xx | nombre del error HTTP en `snake_case` (`method_not_allowed`, `internal_server_error`…) | Errores HTTP genéricos. |

## Parámetro `?period=`

Los endpoints marcados con **P** aceptan `?period=AAAA-T` (por ejemplo `?period=2026-1`). Sin él usan el período vigente de la universidad. Un código inexistente → 404 `not_found` ("No existe ese período académico.").

## Formas reutilizadas

**Comparación** (ver [metricas.md](metricas.md)):

```json
{ "value": 285, "previous": 269, "change": 5.9, "changeKind": "percent" }
```

`changeKind`: `percent` (conteos y montos), `points` (tasas en %), `absolute` (notas).

**Persona**:

```json
{ "profileId": "uuid", "name": "Nombres Apellido Apellido", "email": "ajnavarrov1@cul.edu.co" }
```

**Métricas compactas** (`compact`, en tablas):

```json
{
  "students": { "value": 60, "previous": 57, "change": 5.3, "changeKind": "percent" },
  "averageGrade": 3.41, "approvalRate": 78.2, "attendanceRate": 88.5, "desertionRate": 3.1
}
```

**Resumen de facultad** (`faculty_summary`):

```json
{
  "id": "uuid", "name": "Facultad de Ingeniería", "code": "ING", "isActive": true,
  "programCount": 3, "dean": { "profileId": "…", "name": "…", "email": "…" }, "metrics": { "…compact" }
}
```

**Resumen de programa** (`program_summary`):

```json
{
  "id": "uuid", "name": "Ingeniería de Sistemas", "code": "SIS", "level": "pregrado", "modality": "presencial",
  "durationSemesters": 10, "isActive": true, "faculty": { "id": "uuid", "name": "Facultad de Ingeniería" },
  "director": { "…persona" }, "metrics": { "…compact" }
}
```

**Usuario actual** (`me`):

```json
{
  "user": { "id": "uuid", "email": "rector@cul.edu.co", "name": "…" },
  "university": { "name": "Corporación Universitaria Latinoamericana", "shortName": "CUL", "domain": "cul.edu.co" },
  "roles": [ { "role": "decano", "faculty": { "id": "uuid", "name": "…" } }, { "role": "profesor" } ],
  "primaryRole": "decano",
  "permissions": [ "curriculum.read", "faculties.read", "…" ]
}
```

## Endpoints

| Método | Ruta | Permiso | P |
| --- | --- | --- | :-: |
| GET | `/health` | público | |
| POST | `/auth/identify` | público | |
| POST | `/auth/activate` | público | |
| POST | `/auth/login` | público | |
| POST | `/auth/logout` | sesión opcional (CSRF si hay sesión) | |
| GET | `/auth/me` | sesión | |
| GET | `/periods` | sesión | |
| GET | `/metrics/overview` | `metrics.university` | P |
| GET | `/metrics/faculties/<facultyId>` | `metrics.faculty` + alcance | P |
| GET | `/metrics/programs/<programId>` | `metrics.program` + alcance | P |
| GET | `/faculties` | `faculties.read` (filtrado por alcance) | P |
| POST | `/faculties` | `faculties.manage` | P |
| PATCH | `/faculties/<facultyId>` | `faculties.manage` + alcance | P |
| GET | `/faculties/<facultyId>/dean-candidates` | `deans.assign` + alcance | |
| PUT | `/faculties/<facultyId>/dean` | `deans.assign` + alcance | |
| GET | `/programs` | `programs.read` (filtrado por alcance) | P |
| GET | `/programs/<programId>` | `programs.read` + alcance | P |
| GET | `/programs/<programId>/curriculum` | `curriculum.read` + alcance | |
| POST | `/programs/<programId>/curriculum` | `curriculum.manage` + alcance | |
| DELETE | `/programs/<programId>/curriculum/<entryId>` | `curriculum.manage` + alcance | |
| GET | `/performance/deans` | `performance.read` (filtrado por alcance) | P |
| GET | `/performance/directors` | `performance.read` (filtrado por alcance) | P |
| GET | `/performance/professors` | `performance.read` y `professors.read` (filtrado por alcance) | P |
| GET | `/finance/overview` | `finance.read` (solo rector) | P |
| GET | `/students` | `students.read` (filtrado por alcance) | |
| POST | `/periods` | `periods.manage` (rector) | |
| PATCH | `/periods/<code>` | `periods.manage` — `{enrollmentOpen}` | |
| GET | `/offer?programId=` | `offer.read` + alcance | P |
| POST | `/offer/sections` | `offer.manage` + programa propio | |
| PATCH · DELETE | `/offer/sections/<id>` | `offer.manage` + programa propio | |
| POST | `/offer/sections/<id>/publish` | `offer.manage` + programa propio | |
| GET | `/enrollment/offer` | `enrollment.self` | |
| POST | `/enrollment/validate` | `enrollment.self` — `{sectionIds}` | |
| POST | `/enrollment/confirm` | `enrollment.self` — transaccional | |
| GET | `/sections/<id>` | sesión + acceso `view` al grupo | |
| GET | `/sections/<id>/students` · `/gradebook` · `/sessions` | `sections.read` + acceso (no estudiantes) | |
| POST | `/sections/<id>/assessments` · `/sessions` · `/meetings` · `/activities` | `teaching.manage` + profesor del grupo | |
| PATCH · DELETE | `/assessments/<id>` | `teaching.manage` + profesor del grupo | |
| PUT | `/assessments/<id>/grades` | `teaching.manage` — `{grades:[{enrollmentId, score}], reason?}` | |
| GET | `/assessments/<id>/history` | `teaching.manage` | |
| POST | `/assessments/<id>/publish` | `teaching.manage` | |
| GET · PUT | `/sessions/<id>/attendance` | `sections.read` / `teaching.manage` | |
| GET | `/sections/<id>/meetings` · `/activities` | sesión + acceso `view` (el estudiante solo ve lo publicado) | |
| POST | `/meetings/<id>/cancel` | `teaching.manage` | |
| GET | `/teaching/dashboard` | `teaching.manage` | |
| GET · PATCH · DELETE | `/activities/<id>` | sesión + acceso / `teaching.manage` | |
| POST | `/activities/<id>/files` | `teaching.manage` — multipart | |
| GET | `/activities/<id>/submissions` | `teaching.manage` | |
| POST | `/activities/<id>/submission` | `coursework.self` — multipart (`text`, `files`) | |
| PATCH | `/submissions/<id>` | `teaching.manage` — `{score, feedback}` | |
| GET | `/files/<id>` | sesión + autorización por archivo | |
| GET | `/me/student/dashboard` · `/me/courses/<sectionId>` · `/me/history` · `/me/progress` | `coursework.self` | |
| GET | `/ratings/pending` | `ratings.submit` | |
| POST | `/ratings` | `ratings.submit` — `{professorId, periodCode, stars}` | |
| GET | `/ratings/professors/<id>` | sesión + alcance (o el propio profesor) | |
| GET | `/reports/students/<id>` | `students.read` + alcance | P |
| GET | `/reports/professors` · `/reports/professors/<id>` | `professors.read` + alcance | P |
| GET | `/reports/programs/<id>/insights` | `metrics.program` + alcance | P |
| GET | `/reports/faculties/<id>/directors` | `metrics.faculty` + alcance | P |
| GET | `/alerts` | `alerts.read` + alcance | P |
| GET | `/contacts` | `messages.use` — personas a las que puedes escribir | |
| GET · POST | `/conversations` | `messages.use` | |
| GET | `/sections/<id>/conversation` | `messages.use` + profesor o inscrito | |
| GET · POST | `/conversations/<id>/messages` | `messages.use` + miembro (`?after=` para sondeo) | |
| POST | `/conversations/<id>/read` | `messages.use` + miembro | |
| GET | `/notifications` | `notifications.read` | |
| POST | `/notifications/read` | `notifications.read` — `{ids?}` (vacío = todas) | |
| POST | `/announcements` | rector (universidad) o decano (`facultyId`) | |

Todas las rutas van precedidas de `/api/v1`.

### Salud

#### `GET /health`
Ejecuta `SELECT 1` en la base.

```json
{ "status": "ok", "service": "unihub-api", "database": "ok" }
```

Si la base no responde, error 500. Úsalo en monitoreo y en el proxy inverso.

### Acceso

#### `POST /auth/identify`
Cuerpo: `{ "email": "persona1@cul.edu.co" }` (3–254 caracteres).
Respuesta: `{ "next": "activate", "activationCodeRequired": true }` si la cuenta está pendiente; `{ "next": "password" }` en cualquier otro caso (no revela si el correo existe).
Errores: 422 `invalid_email`, `personal_email`, `unknown_domain`, `invalid_request`.

#### `POST /auth/activate`
Primer ingreso. Cuerpo:

```json
{ "email": "persona1@cul.edu.co", "activationCode": "ABCD-EFGH", "password": "Clave-segura-2026" }
```

`activationCode` es opcional solo si `ACTIVATION_CODE_REQUIRED=false`. Respuesta 200: objeto **me** + cookies `unihub_session` y `unihub_csrf`.
Errores: 400 `activation_failed`, 422 `weak_password`, 429 `account_locked`, 422 de dominio.

#### `POST /auth/login`
Cuerpo: `{ "email": "…", "password": "…" }` (contraseña de 1–128 caracteres). Respuesta 200: **me** + cookies.
Errores: 401 `invalid_credentials`, 429 `account_locked`, 422 de dominio.

#### `POST /auth/logout`
Sin cuerpo. Revoca la sesión y borra las cookies. Respuesta: `{ "status": "signed_out" }`. Con sesión, exige `X-CSRF-Token` (si no, 403 `csrf_failed`).

#### `GET /auth/me`
Respuesta: **me**. 401 sin sesión.

### Institución

#### `GET /periods`
Períodos de la universidad del usuario, en orden cronológico:

```json
[ { "code": "2026-2", "startsOn": "2026-08-03", "endsOn": "2026-12-04", "isCurrent": true } ]
```

### Métricas

#### `GET /metrics/overview` · P
Universidad completa.

```json
{
  "period": "2026-2", "previousPeriod": "2026-1", "isCurrentPeriod": true,
  "faculties": 5, "programs": 10,
  "students": { "…comparación" }, "newStudents": { }, "graduates": { }, "professors": { },
  "averageGrade": { "…absolute" }, "approvalRate": { "…points" }, "attendanceRate": { },
  "desertionRate": { }, "retentionRate": { },
  "evolution": [ { "period": "2024-1", "students": 228, "averageGrade": 3.38, "approvalRate": 74.1,
                   "desertionRate": null, "attendanceRate": 87.9 } ]
}
```

#### `GET /metrics/faculties/<facultyId>` · P
Lo mismo que `overview` para la facultad, más `"faculty"` (resumen de facultad) y `"programs"` (lista de resúmenes de **todos** sus programas, incluidos los inactivos; filtra por `isActive` si hace falta). 404 si no existe en la universidad; 403 fuera del alcance.

#### `GET /metrics/programs/<programId>` · P
Lo mismo que `overview` para el programa, más `"program"` (resumen de programa).

### Facultades

#### `GET /faculties` · P
Lista de resúmenes de facultad, ordenada por nombre. El rector ve todas; el decano, solo la suya.

#### `POST /faculties` · P
Cuerpo: `{ "name": "Facultad de Artes", "code": "ART" }` (`name` 3–160; `code` 2–20 caracteres `A-Z a-z 0-9 _ -`, se guarda en mayúsculas). Respuesta **201**: resumen de facultad. 409 `duplicate_faculty` si el nombre o el código ya existen.

#### `PATCH /faculties/<facultyId>` · P
Cuerpo con cualquiera de: `{ "name": "…", "code": "…", "isActive": false }`. Respuesta: resumen de facultad. 409 `duplicate_faculty`.

#### `GET /faculties/<facultyId>/dean-candidates`
Profesores activos de la universidad que tienen cuenta, primero los de esa facultad:

```json
[ { "professorId": "uuid", "name": "…", "email": "…", "sameFaculty": true, "academicDegree": "doctorado" } ]
```

#### `PUT /faculties/<facultyId>/dean`
Cuerpo: `{ "professorId": "uuid" }`. Cierra el período del decano vigente (`ends_on = hoy`) y crea el nuevo nombramiento. Si el profesor ya es el decano vigente, no cambia nada. Respuesta: `{ "dean": { "…persona" } }`.
Errores: 422 `invalid_professor` (no existe, es de otra universidad o está inactivo), 409 `missing_account` (el profesor no tiene cuenta).

### Programas y pénsum

#### `GET /programs` · P
Query opcional: `facultyId=<uuid>`. Lista de resúmenes de programa, ordenada por facultad y nombre, filtrada por alcance.

#### `GET /programs/<programId>` · P
Resumen de programa.

#### `GET /programs/<programId>/curriculum`

```json
{
  "programId": "uuid", "durationSemesters": 10, "totalCredits": 97, "totalSubjects": 30,
  "levels": [
    { "level": 1, "subjects": [ { "id": "uuid-entrada-pensum", "subjectId": "uuid", "code": "SIS011",
                                   "name": "Cálculo Diferencial", "credits": 4, "isRequired": true } ] }
  ]
}
```

`levels` siempre trae de 1 a `durationSemesters`, aunque algún semestre esté vacío. `id` es el de la entrada del pénsum (lo que se usa para borrar).

#### `POST /programs/<programId>/curriculum`
Agrega una asignatura existente o crea una nueva. Cuerpo:

```json
{ "level": 3, "subjectId": "uuid", "isRequired": true }
```

o

```json
{ "level": 3, "name": "Computación Cuántica", "credits": 3, "isRequired": false }
```

`level` 1–14 y ≤ duración del programa; `credits` 1–12; `isRequired` por defecto `true`. Una asignatura nueva se crea en la facultad del programa con código `<hasta 4 primeras letras del código del programa en mayúsculas>-N<3 dígitos>`, usando el primer número libre (p. ej. `SIS-N001`, `SIS-N002`); nunca choca con códigos existentes. Respuesta **201**: el pénsum completo.
Errores: 422 `invalid_level`, 422 `invalid_subject` (falta nombre o créditos), 404 asignatura inexistente, 409 `duplicate_subject`.

#### `DELETE /programs/<programId>/curriculum/<entryId>`
Quita la entrada del pénsum. La asignatura se conserva (grupos, notas e historial anteriores la siguen usando) y puede volver a agregarse con `subjectId`. Respuesta: el pénsum completo. 404 si la entrada no es de ese programa.

### Desempeño

#### `GET /performance/deans` · P
Decanos vigentes dentro del alcance, ordenados por facultad:

```json
[ { "name": "…", "email": "…", "since": "2024-01-15",
    "unit": { "type": "faculty", "id": "uuid", "name": "Facultad de Ingeniería" }, "metrics": { "…compact" } } ]
```

#### `GET /performance/directors` · P
Igual, con `"unit": { "type": "program", "id", "name", "faculty" }`, ordenados por facultad y programa.

#### `GET /performance/professors` · P
Profesores con grupos en el período dentro del alcance, ordenados por rendimiento descendente:

```json
[ { "professorId": "uuid", "name": "…", "email": "…", "faculty": "…", "academicDegree": "maestria",
    "employment": "planta", "sections": 4, "students": 63, "averageGrade": 3.52,
    "approvalRate": 81.0, "attendanceRate": 89.4 } ]
```

### Finanzas

#### `GET /finance/overview` · P
Solo rector.

```json
{
  "period": "2026-2", "previousPeriod": "2026-1", "currency": "COP",
  "billed": { "…comparación percent" }, "collected": { }, "outstanding": { }, "discounts": { },
  "collectionRate": { "value": 86.5, "previous": 96.7, "change": -10.2, "changeKind": "points" },
  "studentsBilled": 285,
  "byFaculty": [ { "id": "uuid", "name": "…", "gross": 0, "discounts": 0, "billed": 0, "collected": 0,
                   "outstanding": 0, "collectionRate": 0.0, "charges": 0, "students": 0 } ],
  "byProgram": [ { "id": "uuid", "name": "…", "faculty": "…", "…mismas cifras", "tuition": 11887000 } ],
  "evolution": [ { "period": "2024-1", "billed": 0, "collected": 0, "collectionRate": 95.7 } ]
}
```

Montos en pesos enteros. `studentsBilled` y `students` cuentan estudiantes distintos; `charges`, cobros. Los cobros se atribuyen al programa del estudiante en ese período (`student_period_records`). Definiciones en [metricas.md](metricas.md#métricas-financieras-financeoverview-solo-rector).

### Estudiantes

#### `GET /students`
Directorio filtrado por alcance (el rector ve todos; el decano, los de su facultad; el director, los de su programa; el profesor, los de sus grupos). Query opcionales:

| Parámetro | Valores |
| --- | --- |
| `facultyId`, `programId` | UUID (422 si no es válido). Solo reducen el resultado dentro del alcance. |
| `status` | `activo`, `retirado`, `graduado`, `aplazado` (422 si es otro). |
| `q` | Texto: busca en nombre completo, código estudiantil y correo, sin distinguir mayúsculas. |
| `page` | ≥ 1 (por defecto 1). |
| `perPage` | 1–100 (por defecto 25). |

```json
{
  "total": 285, "page": 1, "perPage": 25,
  "items": [ { "id": "uuid", "code": "20252SIS004", "name": "…", "email": "…", "level": 3, "status": "activo",
               "program": { "id": "uuid", "name": "…" }, "faculty": { "id": "uuid", "name": "…" } } ]
}
```

Ordenado por primer apellido y nombres. `status` y `level` son los **actuales** del estudiante (tabla `students`).

### Operación académica de los cinco roles

Las reglas de negocio de estos endpoints (choques de horario, matrícula transaccional, historial de notas, archivos, anonimato de valoraciones, alertas, política de mensajería) están en [roles-y-operacion-academica.md](roles-y-operacion-academica.md). Puntos de contrato:

- **409 `conflict`** con `details.conflicts` cuando un grupo choca con otro del mismo profesor o en la misma aula; con `details.problems` cuando la matrícula no es válida (choque, sin cupo, asignatura duplicada, aprobada o en curso, fuera del pénsum, matrícula cerrada). La matrícula es todo o nada.
- `POST /enrollment/validate` nunca escribe: devuelve `{ok, problems, credits, blocks}` para la vista previa.
- Los envíos con archivos son `multipart/form-data` (campo `files`, repetible). Tamaño y tipo se validan en el servidor; ver `MAX_CONTENT_LENGTH_MB` y `universities.max_upload_mb`.
- `GET /files/<id>` responde el archivo como descarga (`Content-Disposition: attachment`, sin caché); 403 si el usuario no tiene acceso a él y 404 si no existe o sus bytes ya no están en disco.
- `GET /ratings/professors/<id>` devuelve `average: null` y `enough: false` cuando hay menos respuestas que `rating_min_responses`.

## Probar con `curl`

```bash
BASE=http://127.0.0.1:5180/api/v1
curl -s $BASE/health

# Iniciar sesión guardando cookies
curl -s -c /tmp/unihub.cookies -H 'Content-Type: application/json' \
  -d '{"email":"rector@cul.edu.co","password":"<tu contraseña>"}' $BASE/auth/login

curl -s -b /tmp/unihub.cookies "$BASE/metrics/overview?period=2026-1"

# Peticiones que modifican: enviar el token CSRF
CSRF=$(awk '$6=="unihub_csrf"{print $7}' /tmp/unihub.cookies)
curl -s -b /tmp/unihub.cookies -H "X-CSRF-Token: $CSRF" -X POST $BASE/auth/logout
rm /tmp/unihub.cookies
```

Con `SESSION_COOKIE_SECURE=true`, `curl` contra `http://` no reenviará las cookies; prueba contra la URL `https://` del proxy.
