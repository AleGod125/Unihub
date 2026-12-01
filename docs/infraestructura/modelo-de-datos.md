# Modelo de datos

El esquema lo definen los modelos SQLAlchemy de `backend/app/models/` y lo crean las migraciones de `backend/migrations/versions/` (ver [migraciones.md](migraciones.md)). Son **38 tablas**: 37 de UniHub más `alembic_version`. La migración `0004` añadió las 16 de la operación académica de los cinco roles.

## Convenciones comunes

- **Claves UUID.** Todas las tablas usan `id uuid` como clave primaria, generada en Python con `uuid4()`. Motivos (documentados en `models/base.py`): no se pueden adivinar ni recorrer (`/faculties/1`, `/faculties/2`…), se pueden exponer en URLs y permiten combinar datos de varios servidores sin choques de identificadores.
- **Marcas de tiempo.** Todas tienen `created_at` y `updated_at` (`timestamptz`, `now()` por defecto; `updated_at` se actualiza desde la aplicación).
- **Enums como texto + CHECK.** Los campos de estado se guardan como `varchar(32)` con una restricción `ck_<tabla>_<enum>` que limita los valores (no se usan enums nativos de PostgreSQL porque son más difíciles de migrar). Ver [migraciones.md](migraciones.md).
- **`is_synthetic`.** La columna `profiles.is_synthetic` (por defecto `false`) marca a las personas inventadas por `flask unihub seed-demo`. Permite identificarlas y borrarlas antes de cargar personas reales. Estudiantes, profesores y usuarios heredan esa marca a través de su perfil.
- **Multi-institución.** Casi todo cuelga de `universities` (directamente con `university_id` o a través de facultad/programa). Una misma base puede alojar varias universidades; cada usuario solo ve la suya.
- **Escala de notas.** 0,0 a 5,0; se aprueba con 3,0.
- Nombres de restricciones e índices: ver la convención en [migraciones.md](migraciones.md#convención-de-nombres).

## El árbol institucional

```
Universidad (universities)
 ├─ Períodos académicos (academic_periods)          2026-1, 2026-2…
 └─ Facultad (faculties)
     └─ Programa (programs)
         ├─ Pénsum (program_curriculum) ──► Asignatura (subjects, de una facultad)
         │                                    │
         │        Grupo (course_sections) ◄───┘  asignatura + período + programa
         │         ├─ Profesor (professors)
         │         ├─ Evaluaciones (assessments) ──► Notas (grades)
         │         └─ Estudiantes inscritos (enrollments) ──► Notas (grades)
         │                                                └─► Asistencia (attendance)
         └─ Estudiantes (students) ──► Historial por período (student_period_records)
                                   └─► Finanzas: cobros (student_charges) ──► pagos (payments)
                                       Tarifas por programa y período (tuition_fees)

Personas: profiles (persona) ─ users (cuenta) ─ role_assignments (rol + alcance)
                             ├─ students
                             └─ professors
Sesiones: user_sessions
```

## Diagrama entidad-relación

```mermaid
erDiagram
    universities ||--o{ academic_periods : "tiene"
    universities ||--o{ faculties : "tiene"
    universities ||--o{ profiles : "tiene"
    universities ||--o{ users : "tiene"
    universities ||--o{ subjects : "tiene"
    faculties ||--o{ programs : "agrupa"
    faculties ||--o{ subjects : "dicta"
    faculties ||--o{ professors : "adscribe"
    programs ||--o{ program_curriculum : "pénsum"
    subjects ||--o{ program_curriculum : "aparece en"
    subjects ||--o{ course_sections : "se abre en"
    academic_periods ||--o{ course_sections : "en"
    programs ||--o{ course_sections : "para"
    professors |o--o{ course_sections : "dicta"
    course_sections ||--o{ enrollments : "inscribe"
    students ||--o{ enrollments : "se inscribe"
    course_sections ||--o{ assessments : "evalúa"
    assessments ||--o{ grades : "califica"
    enrollments ||--o{ grades : "recibe"
    course_sections ||--o{ attendance : "registra"
    enrollments ||--o{ attendance : "asiste"
    profiles ||--o| users : "cuenta"
    profiles ||--o| students : "es"
    profiles ||--o| professors : "es"
    users ||--o{ role_assignments : "tiene"
    faculties |o--o{ role_assignments : "decano de"
    programs |o--o{ role_assignments : "director de"
    programs ||--o{ students : "matricula"
    academic_periods ||--o{ students : "ingreso"
    students ||--o{ student_period_records : "historial"
    academic_periods ||--o{ student_period_records : "en"
    programs ||--o{ student_period_records : "en"
    programs ||--o{ tuition_fees : "precio"
    academic_periods ||--o{ tuition_fees : "en"
    students ||--o{ student_charges : "cobro"
    academic_periods ||--o{ student_charges : "en"
    student_charges ||--o{ payments : "pagos"
    users ||--o{ user_sessions : "sesiones"

    universities {
        uuid id PK
        string email_domain UK
    }
    faculties {
        uuid id PK
        uuid university_id FK
        string code
    }
    programs {
        uuid id PK
        uuid faculty_id FK
        string code
        int duration_semesters
    }
    subjects {
        uuid id PK
        uuid faculty_id FK
        string code
        smallint credits
    }
    course_sections {
        uuid id PK
        uuid subject_id FK
        uuid period_id FK
        uuid program_id FK
        uuid professor_id FK
    }
    enrollments {
        uuid id PK
        uuid section_id FK
        uuid student_id FK
        numeric final_grade
    }
    users {
        uuid id PK
        uuid profile_id FK
        string email UK
        string status
    }
    role_assignments {
        uuid id PK
        uuid user_id FK
        string role
        uuid faculty_id FK
        uuid program_id FK
        date ends_on
    }
    students {
        uuid id PK
        uuid profile_id FK
        uuid program_id FK
        string status
    }
    student_period_records {
        uuid id PK
        uuid student_id FK
        uuid period_id FK
        string status
    }
    student_charges {
        uuid id PK
        uuid student_id FK
        uuid period_id FK
        numeric net_amount
    }
```

### Operación académica (migración `0004`)

```mermaid
erDiagram
    course_sections ||--o{ section_meetings : "franjas"
    course_sections ||--o{ class_sessions : "sesiones"
    class_sessions ||--o{ attendance : "asistencia"
    assessments ||--o{ grade_changes : "historial"
    course_sections ||--o{ activities : "actividades"
    activities ||--o{ submissions : "entregas"
    enrollments ||--o{ submissions : "de"
    activities }o--o{ stored_files : "activity_files"
    submissions }o--o{ stored_files : "submission_files"
    course_sections ||--o{ meetings : "reuniones"
    course_sections ||--o| conversations : "canal del grupo"
    conversations ||--o{ conversation_members : "miembros"
    conversations ||--o{ messages : "mensajes"
    users ||--o{ notifications : "recibe"
    professors ||--o{ professor_ratings : "anónimas"
    students ||--o{ rating_receipts : "ya valoró"
```

`professor_ratings` y `rating_receipts` no tienen ninguna relación entre sí: es lo que garantiza el anonimato.

## Tablas

En las columnas se omiten `id`, `created_at` y `updated_at`, que tienen todas. "FK →" indica la tabla referida y la acción al borrar el padre.

### Institución

#### `universities`
La institución. Su dominio de correo decide quién puede ingresar.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `name` | varchar(200) | Nombre completo. |
| `short_name` | varchar(40) | Sigla (CUL). |
| `email_domain` | varchar(120) | **Único.** Solo correos de este dominio pueden iniciar sesión (p. ej. `cul.edu.co`). |
| `city` | varchar(120) | Opcional. |
| `passing_grade` | numeric(3,2) | Nota aprobatoria (3,00). |
| `alert_attendance_below` | numeric(5,2) | Umbral de asistencia de las alertas (80 %). |
| `alert_failing_subjects` | smallint | Asignaturas por debajo de la nota aprobatoria que disparan alerta (2). |
| `alert_missing_submissions` | smallint | Actividades vencidas sin entregar que disparan alerta (3). |
| `alert_grade_drop` | numeric(3,2) | Descenso del promedio frente al período anterior (0,50). |
| `rating_min_responses` | smallint | Respuestas mínimas para mostrar la valoración de un profesor (5). |
| `max_upload_mb` | smallint | Tamaño máximo por archivo subido (20 MB). |

Las reglas académicas son de cada institución; ninguna es una verdad universal. Hoy se cambian por SQL (no hay pantalla de configuración).

#### `academic_periods`
Un semestre (`2026-2`). Toda métrica se calcula por período.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK → universities (CASCADE). |
| `code` | varchar(10) | `AAAA-T`. Único por universidad (`uq_academic_periods_university_id_code`). |
| `year`, `term` | smallint | Año y término (1 o 2). |
| `starts_on`, `ends_on` | date | Fechas. El "período anterior" es el de `starts_on` inmediatamente menor. |
| `is_current` | boolean | Período vigente: el que usa la API cuando no se envía `?period=`. |
| `enrollment_open` | boolean | Matrícula abierta. La API permite abrirla en un solo período a la vez y nunca en uno terminado. |

Índice único parcial `uq_academic_periods_current` sobre `university_id` donde `is_current` (migración `0002`): como máximo **un período vigente por universidad**. Para cambiar de período vigente, desmarca el actual y marca el nuevo en la misma transacción (primero el `false`, luego el `true`).

#### `faculties`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK → universities (CASCADE). |
| `name` | varchar(160) | Único por universidad. |
| `code` | varchar(20) | Único por universidad. La API lo guarda en mayúsculas. |
| `is_active` | boolean | Las inactivas no cuentan en los totales de estructura. |

#### `programs`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `faculty_id` | uuid | FK → faculties (RESTRICT: no se puede borrar una facultad con programas). |
| `name`, `code` | varchar | Únicos por facultad. |
| `level` | enum | `tecnico`, `tecnologo`, `pregrado` (defecto), `especializacion`, `maestria`, `doctorado`. |
| `modality` | enum | `presencial` (defecto), `virtual`, `hibrida`. |
| `duration_semesters` | integer | Número de semestres del pénsum. |
| `is_active` | boolean | |

### Pénsum y docencia

#### `subjects` (asignaturas)
| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK → universities (CASCADE). |
| `faculty_id` | uuid | FK → faculties (RESTRICT). Facultad dueña de la asignatura (la que la dicta). |
| `code` | varchar(20) | Único por universidad. Las asignaturas creadas desde la aplicación (`POST /programs/<id>/curriculum`) reciben `<PROGRAMA>-N<número de 3 dígitos>`, el primer número libre (p. ej. `SIS-N001`); las del generador de demo usan `<PROGRAMA><semestre><1-3>` (p. ej. `SIS011`). |
| `name` | varchar(160) | |
| `credits` | smallint | `ck_subjects_credits_positive`: > 0. |

#### `program_curriculum` (pénsum)
Una asignatura dentro del plan de estudios de un programa, en un semestre.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `program_id` | uuid | FK → programs (CASCADE). |
| `subject_id` | uuid | FK → subjects (RESTRICT). |
| `semester_level` | smallint | `ck_program_curriculum_level_range`: entre 1 y 14. La API además exige que no supere `programs.duration_semesters`. |
| `is_required` | boolean | Obligatoria (por defecto) u optativa. |

Única: (`program_id`, `subject_id`): una asignatura aparece una sola vez en el pénsum de un programa. La misma asignatura sí puede estar en el pénsum de varios programas. Quitar una asignatura del pénsum borra solo esta fila: la asignatura (`subjects`) se conserva, porque grupos, notas e historial de períodos anteriores la siguen referenciando.

#### `course_sections` (grupos)
Un grupo de una asignatura en un período para un programa: "Cálculo I, grupo A, 2026-2".

| Columna | Tipo | Notas |
| --- | --- | --- |
| `subject_id` | uuid | FK → subjects (RESTRICT). |
| `period_id` | uuid | FK → academic_periods (RESTRICT). |
| `program_id` | uuid | FK → programs (RESTRICT). Programa al que pertenece el grupo; define a qué unidad se atribuyen sus métricas. |
| `professor_id` | uuid | FK → professors (SET NULL). Opcional. |
| `group_code` | varchar(10) | `A`, `B`… |
| `capacity` | smallint | Cupo (40 por defecto). La matrícula lo valida bajo bloqueo de fila; no puede bajar de los inscritos. |
| `status` | enum | `borrador` (al crearlo desde la aplicación), `publicado` (aparece en la matrícula; valor por defecto del servidor, así los grupos históricos quedaron publicados) o `cerrado`. |
| `modality` | enum | `presencial` (defecto), `virtual`, `hibrida`. |

Única: (`subject_id`, `period_id`, `program_id`, `group_code`).

#### `enrollments` (inscripciones)
| Columna | Tipo | Notas |
| --- | --- | --- |
| `section_id` | uuid | FK → course_sections (CASCADE). |
| `student_id` | uuid | FK → students (CASCADE). |
| `status` | enum | `inscrito` (defecto) o `cancelado`. Solo `inscrito` cuenta en las métricas de notas. |
| `final_grade` | numeric(3,2) | Se llena al cerrar el período. `ck_enrollments_final_grade_range`: nula o entre 0 y 5. |
| `passed` | boolean | `final_grade >= 3.0`. |

Única: (`section_id`, `student_id`).

#### `assessments` (evaluaciones)
| Columna | Tipo | Notas |
| --- | --- | --- |
| `section_id` | uuid | FK → course_sections (CASCADE). |
| `name` | varchar(120) | "Primer corte"… |
| `weight` | numeric(5,2) | Porcentaje de la nota final. `ck_assessments_weight_range`: > 0 y ≤ 100. No hay restricción de que los pesos de un grupo sumen 100. |
| `due_on` | date | Opcional. |
| `description` | text | Opcional. |
| `is_published` | boolean | Los estudiantes solo ven la evaluación y sus notas cuando es verdadero. Las nuevas nacen sin publicar; las existentes quedaron publicadas. |

La API impide que las ponderaciones de un grupo sumen más de 100.

#### `grades` (notas)
| Columna | Tipo | Notas |
| --- | --- | --- |
| `assessment_id` | uuid | FK → assessments (CASCADE). |
| `enrollment_id` | uuid | FK → enrollments (CASCADE). |
| `score` | numeric(3,2) | `ck_grades_score_range`: entre 0 y 5. |

Única: (`assessment_id`, `enrollment_id`).

#### `grade_changes` (historial de notas)
Una fila por cada nota **modificada** después de registrarse (la primera escritura no genera fila).

| Columna | Tipo | Notas |
| --- | --- | --- |
| `assessment_id`, `enrollment_id` | uuid | FK (CASCADE). |
| `old_score`, `new_score` | numeric(3,2) | Antes y después (nulo = sin nota). |
| `changed_by` | uuid | FK → users (SET NULL). |
| `changed_at` | timestamptz | |
| `reason` | varchar(200) | Motivo que escribe el profesor. |

#### `section_meetings` (franjas del horario)
Una franja semanal de un grupo; es lo que el estudiante combina al matricularse.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `section_id` | uuid | FK → course_sections (CASCADE). |
| `weekday` | smallint | ISO: 1 = lunes … 7 = domingo. `ck_…_weekday_range`. |
| `starts_at`, `ends_at` | time | `ck_…_ends_after_start`. |
| `room` | varchar(40) | Aula, opcional. Dos grupos no pueden coincidir en la misma aula (validado por la API). |

#### `class_sessions` (sesiones de clase)
Una clase dictada en una fecha. La asistencia pertenece a ella.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `section_id` | uuid | FK → course_sections (CASCADE). |
| `session_date` | date | Única con `section_id`: una sesión por grupo y día. |
| `topic` | varchar(200) | Tema, opcional. |

#### `attendance` (asistencia)
| Columna | Tipo | Notas |
| --- | --- | --- |
| `section_id` | uuid | FK → course_sections (CASCADE). Desnormalizado: las métricas lo leen directamente. |
| `session_id` | uuid | FK → class_sessions (CASCADE). **Obligatorio** desde `0004`. |
| `enrollment_id` | uuid | FK → enrollments (CASCADE). |
| `session_date` | date | Fecha de la clase (copia de la sesión). |
| `status` | enum | `presente`, `ausente`, `tarde`, `justificada`. |

Única: (`enrollment_id`, `session_date`): una marca por estudiante, grupo y día.

### Actividades, entregas y archivos

#### `stored_files`
Metadatos de un archivo subido. Los bytes están en `UPLOAD_ROOT`, nunca en una carpeta pública.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK (CASCADE). |
| `uploaded_by` | uuid | FK → users (SET NULL). |
| `original_name`, `content_type`, `size_bytes`, `sha256` | | Lo que se muestra y se verifica. |
| `storage_key` | varchar(255) | **Única.** Ruta aleatoria relativa a `UPLOAD_ROOT`; nunca se deriva de datos del usuario. |

#### `activities`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `section_id` | uuid | FK → course_sections (CASCADE). |
| `kind` | enum | `tarea`, `proyecto`, `material`. |
| `title`, `description`, `instructions` | | |
| `status` | enum | `borrador` o `publicada`. Solo las publicadas (y con `publish_at` cumplido) las ve el estudiante. |
| `publish_at`, `due_at` | timestamptz | Opcionales. |
| `max_score` | numeric(3,2) | Opcional; entre 0 y 5. |
| `accepts_files`, `accepts_text` | boolean | Qué puede entregar el estudiante. |

`activity_files` (`activity_id`, `file_id`) enlaza los adjuntos.

#### `submissions` (entregas)
| Columna | Tipo | Notas |
| --- | --- | --- |
| `activity_id` | uuid | FK (CASCADE). |
| `enrollment_id` | uuid | FK (CASCADE). Única con `activity_id`: una entrega por estudiante; volver a entregar la reemplaza. |
| `text_answer` | text | |
| `submitted_at` | timestamptz | Posterior a `due_at` = entrega tardía. |
| `status` | enum | `entregada` o `revisada` (ya no se puede reemplazar). |
| `score`, `feedback`, `reviewed_at`, `reviewed_by` | | Calificación y retroalimentación del profesor. |

`submission_files` (`submission_id`, `file_id`) enlaza los archivos entregados.

#### `meetings` (reuniones)
| Columna | Tipo | Notas |
| --- | --- | --- |
| `section_id` | uuid | FK (CASCADE). |
| `title`, `description` | | |
| `starts_at` | timestamptz | |
| `duration_minutes` | integer | Entre 5 y 600. |
| `mode` | enum | `presencial` (con `location`), `enlace` (con `join_url`, aportado por el profesor) o `integrada` (reservado; la API lo rechaza hasta configurar un proveedor). |
| `status` | enum | `programada` o `cancelada`. |

### Valoraciones anónimas

#### `professor_ratings`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `professor_id`, `period_id` | uuid | FK (CASCADE). |
| `stars` | smallint | Entre 1 y 5. |

Sin estudiante, sin fecha y sin `created_at`: la fila no permite saber quién valoró ni cuándo.

#### `rating_receipts`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `student_id`, `professor_id`, `period_id` | uuid | Única la terna: impide valorar dos veces. No referencia la valoración. |

### Comunicación y auditoría

#### `conversations`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK (CASCADE). |
| `kind` | enum | `privada` o `grupo`. |
| `section_id` | uuid | Solo en `grupo`; índice único parcial: un canal por grupo. |
| `title` | varchar(200) | |
| `last_message_at` | timestamptz | Ordena la bandeja. |

`conversation_members` (`conversation_id`, `user_id`, `last_read_at`, `joined_at`): quién participa y hasta dónde leyó (para contar no leídos).

#### `messages`
`conversation_id` (CASCADE), `sender_id` (SET NULL), `body` (1–4000 caracteres), `created_at`. Índice (`conversation_id`, `created_at`).

#### `notifications`
`user_id` (CASCADE), `kind`, `title`, `body`, `link` (ruta interna a abrir), `read_at`, `created_at`. Índice (`user_id`, `created_at`).

#### `audit_events`
`university_id`, `actor_id` (SET NULL), `action` (`section.publish`, `enrollment.confirm`, `period.enrollment_open`…), `entity`, `entity_id`, `details` (JSON), `created_at`.

### Personas y cuentas

#### `profiles` (personas)
Una persona, tenga o no cuenta.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK → universities (CASCADE). |
| `given_names` | varchar(120) | Nombres. |
| `first_surname`, `second_surname` | varchar(80) | El segundo apellido es opcional. |
| `document_type` | enum | `CC` (defecto), `TI`, `CE`, `PA`. |
| `document_number` | varchar(20) | Único por universidad. |
| `birth_date` | date | Opcional. |
| `gender` | enum | `F`, `M`, `X`; opcional. |
| `is_synthetic` | boolean | `true` para datos inventados (ver arriba). |

#### `users` (cuentas)
La cuenta institucional de una persona.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK → universities (CASCADE). |
| `profile_id` | uuid | FK → profiles (CASCADE). **Único**: una cuenta por persona. |
| `email` | varchar(254) | **Único en toda la base**, siempre en minúsculas. Ver la regla de generación en [seguridad-y-permisos.md](seguridad-y-permisos.md). |
| `password_hash` | varchar(255) | Hash scrypt. Nulo mientras la cuenta está pendiente. |
| `status` | enum | `pending` (defecto, aún no activada), `active`, `disabled`. |
| `activation_code_hash` | varchar(255) | Hash scrypt del código de activación vigente. |
| `activation_expires_at` | timestamptz | Vencimiento del código. |
| `failed_attempts` | smallint | Intentos fallidos seguidos. |
| `locked_until` | timestamptz | Bloqueo temporal. |
| `last_login_at` | timestamptz | |

#### `role_assignments` (roles)
Qué es un usuario y sobre qué parte de la institución. Guarda historia: un rol vigente tiene `ends_on` nulo; al cambiar de decano, el anterior recibe `ends_on` y se crea una fila nueva. Así el desempeño de un período se puede atribuir a quien ocupaba el cargo.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `user_id` | uuid | FK → users (CASCADE). |
| `role` | enum | `rector`, `decano`, `director`, `profesor`, `estudiante`. |
| `university_id` | uuid | FK → universities (CASCADE). |
| `faculty_id` | uuid | FK → faculties (CASCADE). Solo para `decano`. |
| `program_id` | uuid | FK → programs (CASCADE). Solo para `director`. |
| `starts_on` | date | Inicio. |
| `ends_on` | date | Fin; nulo = vigente. |

Restricciones:

- `ck_role_assignments_scope_matches_role`: cada rol lleva exactamente el alcance que necesita.
  - `rector`: sin facultad ni programa.
  - `decano`: con facultad y sin programa.
  - `director`: con programa.
  - `profesor` y `estudiante`: libres (su alcance sale de sus grupos o de su propio registro).
- `uq_role_assignments_current_dean`: índice **único parcial** sobre `faculty_id` donde `role = 'decano' AND ends_on IS NULL`. Un solo decano vigente por facultad.
- `uq_role_assignments_current_director`: índice único parcial sobre `program_id` donde `role = 'director' AND ends_on IS NULL`. Un solo director vigente por programa.

#### `students`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK → universities (CASCADE). |
| `profile_id` | uuid | FK → profiles (CASCADE). Único. |
| `program_id` | uuid | FK → programs (RESTRICT). Programa **actual**. |
| `student_code` | varchar(20) | Código estudiantil, único por universidad. |
| `entry_period_id` | uuid | FK → academic_periods (RESTRICT). Período de ingreso. |
| `current_level` | smallint | Semestre que cursa. |
| `status` | enum | Estado **actual**: `activo` (defecto), `retirado`, `graduado`, `aplazado`. Indexado. |

#### `professors`
| Columna | Tipo | Notas |
| --- | --- | --- |
| `university_id` | uuid | FK → universities (CASCADE). |
| `profile_id` | uuid | FK → profiles (CASCADE). Único. |
| `faculty_id` | uuid | FK → faculties (RESTRICT). Facultad de adscripción. |
| `employment` | enum | `planta` (defecto) o `catedra`. |
| `academic_degree` | enum | `pregrado`, `especializacion`, `maestria`, `doctorado`. |
| `hired_on` | date | Vinculación. |
| `is_active` | boolean | Solo profesores activos pueden ser nombrados decanos. |

### Historial académico

#### `student_period_records`
Qué fue cada estudiante en cada período: nivel, estado y resultados. Una fila por estudiante y período (única: `student_id`, `period_id`).

| Columna | Tipo | Notas |
| --- | --- | --- |
| `student_id` | uuid | FK → students (CASCADE). |
| `period_id` | uuid | FK → academic_periods (CASCADE). |
| `program_id` | uuid | FK → programs (RESTRICT). Programa **en ese período** (un estudiante puede cambiar de programa después). |
| `semester_level` | smallint | Semestre que cursó. |
| `status` | enum | `activo` (estudió el período), `retirado` (desertó durante o antes del período), `graduado` (terminó el programa al final del período), `aplazado` (aplazamiento aprobado). Indexado. |
| `is_new` | boolean | Primer período del estudiante (nuevo ingreso). |
| `period_gpa` | numeric(3,2) | Promedio del período ponderado por créditos (nulo si aún no hay notas finales). |
| `credits_attempted`, `credits_passed` | smallint | Créditos inscritos y aprobados. |

**Por qué existe.** `students.status` solo dice cómo está el estudiante **hoy**. Para medir crecimiento, deserción y retención hay que saber cómo estaba **en cada período**: cuántos estudiaban en 2026-1, cuántos de ellos siguieron en 2026-2, a qué programa pertenecían entonces. Esta tabla es esa foto por período y es la base de las métricas de estudiantes (ver [metricas.md](metricas.md)). También evita recalcular el historial a partir de inscripciones, que no capturan retiros ni aplazamientos.

### Finanzas

Solo las ve el rector. UniHub **registra** cobros y pagos; no procesa pagos (no hay pasarela).

#### `tuition_fees`
Precio de la matrícula de un programa en un período. Única: (`program_id`, `period_id`).

| Columna | Tipo | Notas |
| --- | --- | --- |
| `program_id` | uuid | FK → programs (CASCADE). |
| `period_id` | uuid | FK → academic_periods (CASCADE). |
| `amount` | numeric(14,2) | COP. `ck_tuition_fees_amount_positive`: ≥ 0. |

#### `student_charges`
Lo que se le cobra a un estudiante en un período, después de becas. Única: (`student_id`, `period_id`, `concept`).

| Columna | Tipo | Notas |
| --- | --- | --- |
| `student_id` | uuid | FK → students (CASCADE). |
| `period_id` | uuid | FK → academic_periods (CASCADE). |
| `concept` | varchar(40) | `matricula` por defecto. |
| `gross_amount` | numeric(14,2) | Valor antes de descuentos. |
| `discount_amount` | numeric(14,2) | Becas y descuentos. |
| `net_amount` | numeric(14,2) | `ck_student_charges_net_is_gross_minus_discount`: `net = gross − discount`. |
| `due_on` | date | Vencimiento. |
| `status` | enum | `pendiente` (defecto), `parcial`, `pagado`. |

#### `payments`
Dinero recibido contra un cobro (puede haber varios pagos por cobro, p. ej. cuotas).

| Columna | Tipo | Notas |
| --- | --- | --- |
| `charge_id` | uuid | FK → student_charges (CASCADE). |
| `amount` | numeric(14,2) | `ck_payments_amount_positive`: > 0. |
| `paid_on` | date | |
| `method` | enum | `transferencia`, `tarjeta`, `efectivo`, `credito_educativo`. |

### Sesiones y control

#### `user_sessions`
Sesiones del lado del servidor. La cookie solo lleva un token aleatorio; aquí se guarda su hash SHA-256, de modo que una copia filtrada de la base no sirve para suplantar sesiones.

| Columna | Tipo | Notas |
| --- | --- | --- |
| `user_id` | uuid | FK → users (CASCADE). |
| `token_hash` | varchar(64) | SHA-256 del token de la cookie. Único. |
| `csrf_token` | varchar(64) | Token CSRF de la sesión (en claro; se compara con la cabecera `X-CSRF-Token`). |
| `expires_at` | timestamptz | Vencimiento (`SESSION_TTL_HOURS`). |
| `revoked_at` | timestamptz | Cierre de sesión o revocación. |
| `ip_address` | varchar(64) | IP del cliente. Detrás de un proxy inverso solo es la real si `TRUSTED_PROXIES` está configurado; si no, es la del proxy. |
| `user_agent` | varchar(255) | |

Las filas vencidas no se borran solas; ver limpieza en [base-de-datos.md](base-de-datos.md#tamaño-y-mantenimiento).

#### `alembic_version`
Una fila con la revisión de migración aplicada (hoy `0002`). La gestiona Alembic; no se edita a mano.

## Borrados en cascada (resumen)

- Borrar una **universidad** borra en cascada sus períodos, facultades, perfiles, usuarios, asignaturas, estudiantes, profesores y roles, pero las relaciones `RESTRICT` (programas → facultad, grupos → asignatura/período/programa, estudiantes → programa) pueden bloquear el borrado: en la práctica se borra en orden, como hace `purge_institution_data` en `backend/app/seed/generator.py`.
- Borrar un **grupo** borra sus franjas, sesiones, inscripciones, evaluaciones, notas, historial de notas, asistencia, actividades (y sus entregas), reuniones y su canal de mensajes. La API solo permite borrar grupos en borrador o sin inscritos.
- Borrar un **archivo** (`stored_files`) quita sus enlaces con actividades y entregas; los bytes en disco no se borran automáticamente (limpieza pendiente).
- Borrar un **estudiante** borra sus inscripciones, historial por período y cobros (y estos, sus pagos).
- Borrar un **usuario** borra sus roles y sesiones. Borrar un **perfil** borra su usuario, estudiante y profesor.
- Borrar un **profesor** deja sus grupos sin profesor (`SET NULL`).
