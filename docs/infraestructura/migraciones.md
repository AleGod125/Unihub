# Migraciones (Flask-Migrate / Alembic)

El esquema de la base de datos se versiona con **Flask-Migrate 4.1** sobre **Alembic**. Las migraciones están en `backend/migrations/versions/` y la base guarda la versión aplicada en la tabla `alembic_version`.

Estado actual (head = **`0002`**):

| Revisión | Archivo | Qué hace |
| --- | --- | --- |
| `0001` | `0001_esquema_inicial.py` | Esquema inicial: crea las 21 tablas del modelo. |
| `0002` | `0002_un_solo_periodo_vigente.py` | Índice único parcial `uq_academic_periods_current` sobre `academic_periods(university_id) WHERE is_current`: un solo período vigente por universidad. |

Si una base tuviera dos períodos vigentes en la misma universidad, la `0002` falla al aplicarse; corrige los datos (deja un solo `is_current = true`) y vuelve a arrancar la API.

## Reglas

1. **Nunca** cambies el esquema a mano (`ALTER TABLE` en `psql`). Todo cambio pasa por una migración versionada en git.
2. Los modelos (`backend/app/models/*.py`) son la fuente de verdad; la migración se genera a partir de ellos y **se revisa a mano** antes de aplicarla.
3. Una migración aplicada en producción no se edita: si algo quedó mal, se crea otra migración que lo corrija.
4. Toda migración debe tener un `downgrade()` que funcione.

## Cómo se aplican

El entrypoint del contenedor `api` ejecuta `flask db upgrade` cada vez que arranca (salvo con `RUN_MIGRATIONS=false`). Por eso, en el flujo normal, basta con desplegar el código nuevo y reiniciar la API:

```bash
docker compose up -d --build api                 # desarrollo
docker compose -f compose.yaml -f compose.prod.yaml up -d --build api   # producción
```

También puedes aplicarlas a mano:

```bash
docker compose exec api flask db upgrade
docker compose exec api flask db current         # debe mostrar "<revisión> (head)"
```

## Crear una migración después de cambiar un modelo

### 1. Cambia el modelo

Por ejemplo, agrega una columna en `backend/app/models/people.py`. Recuerda registrar cualquier modelo nuevo en `backend/app/models/__init__.py`, o Alembic no lo verá.

### 2. Asegúrate de que tu base está al día

```bash
docker compose exec api flask db current          # debe estar en (head)
```

### 3. Genera la migración

```bash
docker compose run --rm -e RUN_MIGRATIONS=false api \
  flask db migrate -m "agrega telefono a perfiles" --rev-id 0003
```

- `RUN_MIGRATIONS=false` evita que el entrypoint aplique nada antes de comparar.
- `--rev-id` mantiene la numeración secuencial del proyecto (`0001`, `0002`, …). Usa el número siguiente al último archivo de `versions/`.
- El archivo queda como `backend/migrations/versions/0003_agrega_telefono_a_perfiles.py` (la plantilla es `<revisión>_<mensaje>`). Escribe el mensaje en español, corto y **sin tildes ni eñes**, porque se convierte en nombre de archivo.
- En desarrollo `./backend` está montado en el contenedor, así que el archivo aparece directamente en tu copia del repositorio. En Linux puede quedar con propietario uid 1000 (el usuario `unihub` del contenedor); corrígelo con `sudo chown $(id -u):$(id -g) backend/migrations/versions/0003_*.py` si hace falta.
- Si no hubo cambios, Alembic no crea archivo e imprime `No changes in schema detected.`

### 4. Revisa la migración (obligatorio)

Abre el archivo y comprueba:

- **Restricciones CHECK de enums duplicadas.** Los enums del proyecto se guardan como texto con una restricción CHECK (`str_enum` en `backend/app/models/base.py`, `native_enum=False, create_constraint=True`). Al crear tablas nuevas, el autogenerado de esta versión de Alembic escribe la columna `sa.Enum(..., create_constraint=True)` **y además** dos `sa.CheckConstraint` explícitos con la misma condición, uno con el nombre del enum y otro con `op.f('ck_<tabla>_<enum>')`. Por ejemplo, para `profiles`:

  ```python
  sa.Column('document_type', sa.Enum('CC', 'TI', 'CE', 'PA', name='document_type', native_enum=False, create_constraint=True, length=32), nullable=False),
  ...
  sa.CheckConstraint("document_type IN ('CC', 'TI', 'CE', 'PA')", name='document_type'),                     # BORRAR
  sa.CheckConstraint("document_type IN ('CC', 'TI', 'CE', 'PA')", name=op.f('ck_profiles_document_type')),   # BORRAR
  ```

  **Borra esas dos líneas `sa.CheckConstraint` y deja solo la columna `sa.Enum`**, que ya crea la restricción `ck_<tabla>_<enum>`. Así se hizo en `0001_esquema_inicial.py`. Las demás `sa.CheckConstraint` (las que no repiten una lista `IN (...)` de un enum, como `ck_subjects_credits_positive`) se conservan.
- **Cambios en los valores de un enum o en un CHECK.** Alembic no detecta cambios dentro de una restricción CHECK. Si agregas un valor a un enum (por ejemplo un nuevo estado de estudiante), escribe la migración a mano:

  ```python
  def upgrade():
      op.drop_constraint('ck_students_student_status', 'students', type_='check')
      op.create_check_constraint(
          'ck_students_student_status', 'students',
          "status IN ('activo', 'retirado', 'graduado', 'aplazado', 'egresado')",
      )
  ```

  y el `downgrade()` inverso. Usa `-m` y `--rev-id` con `flask db revision` para crear un archivo vacío: `docker compose run --rm -e RUN_MIGRATIONS=false api flask db revision -m "agrega estado egresado" --rev-id 0004`.
- **Columnas `NOT NULL` en tablas con datos.** Si agregas una columna obligatoria, la migración fallará en una base con filas. Agrega `server_default=` o hazlo en tres pasos (columna nullable → rellenar → `alter_column(nullable=False)`).
- **Renombres.** Alembic interpreta un renombre como "borrar columna + crear columna" (pérdida de datos). Cámbialo por `op.alter_column(..., new_column_name=...)`.
- **Índices parciales.** Los índices únicos parciales (`uq_role_assignments_current_dean`, `uq_role_assignments_current_director`, `uq_academic_periods_current`) llevan `postgresql_where`; si los tocas, verifica que la condición quede igual en `upgrade()` y `downgrade()`.
- **Nombres.** Las restricciones deben seguir la convención de nombres (abajo). Si ves un nombre generado por PostgreSQL (`students_status_check`), algo no usa `op.f(...)`.
- Que `downgrade()` deshaga exactamente lo que hace `upgrade()`.

Para ver el SQL que ejecutará sin tocar la base:

```bash
docker compose run --rm -e RUN_MIGRATIONS=false api flask db upgrade 0002:0003 --sql
```

### 5. Aplica y prueba

```bash
docker compose exec api flask db upgrade
docker compose exec api flask db check            # "No new upgrade operations detected."
docker compose exec api flask db downgrade        # baja una revisión
docker compose exec api flask db upgrade          # y vuelve a subir
docker compose run --rm -e RUN_MIGRATIONS=false -e UNIHUB_ENV=testing api pytest
```

`flask db check` compara los modelos con la base y falla si hay diferencias sin migración: úsalo antes de cada commit que toque modelos. Ten en cuenta que las pruebas crean sus tablas con `db.create_all()` desde los modelos, no con las migraciones; por eso `flask db check` y el ciclo `downgrade`/`upgrade` son los que validan la migración.

### 6. Haz commit del modelo y la migración juntos

## Revertir

```bash
docker compose exec api flask db downgrade          # una revisión atrás
docker compose exec api flask db downgrade 0001     # hasta una revisión concreta (aquí, quita el índice de la 0002)
docker compose exec api flask db downgrade base     # todo: borra todas las tablas
```

Revertir puede borrar columnas o tablas con datos: saca un respaldo antes (`scripts/db/backup.sh`). Si después de revertir arrancas la API normalmente, el entrypoint volverá a aplicar `upgrade`; para quedarte en la versión anterior despliega también el código anterior o arranca con `RUN_MIGRATIONS=false`.

## Comandos de consulta

```bash
docker compose exec api flask db current     # versión aplicada en la base
docker compose exec api flask db heads       # última versión disponible en el código
docker compose exec api flask db history     # todas las migraciones
docker compose exec api flask db check       # ¿faltan migraciones por generar?
```

## Convención de nombres

`backend/app/extensions.py` define una convención en el `MetaData` de SQLAlchemy para que las restricciones tengan nombres estables y predecibles (Alembic los necesita para poder borrarlas o modificarlas después):

| Tipo | Plantilla | Ejemplo real |
| --- | --- | --- |
| Clave primaria | `pk_<tabla>` | `pk_students` |
| Clave foránea | `fk_<tabla>_<columna>_<tabla referida>` | `fk_students_program_id_programs` |
| Única | `uq_<tabla>_<columnas>` | `uq_students_university_id_student_code` |
| Check | `ck_<tabla>_<nombre>` | `ck_grades_score_range`, `ck_students_student_status` |
| Índice | `ix_<tabla>_<columnas>` | `ix_students_status` |

Excepción: los índices únicos parciales tienen nombre explícito (`uq_role_assignments_current_dean`, `uq_role_assignments_current_director`, `uq_academic_periods_current`).

Archivos de migración: `NNNN_descripcion_en_snake_case.py`, con `revision = 'NNNN'` y `down_revision` apuntando a la anterior.

## Configuración relevante

- `backend/app/__init__.py`: `migrate.init_app(app, db, directory="migrations", compare_type=True)`. `compare_type=True` hace que el autogenerado detecte cambios de tipo de columna (por ejemplo `String(80)` → `String(120)`).
- `backend/migrations/env.py`: plantilla estándar de Flask-Migrate; toma la URL de la base de la configuración de Flask (respeta `DATABASE_URL` y `UNIHUB_ENV`) y no genera archivos vacíos cuando no hay cambios.
- Con `UNIHUB_ENV=testing`, los comandos `flask db …` actúan sobre la base `_test`.

## Historial de migraciones

| Revisión | Qué hace |
| --- | --- |
| `0001` | Esquema inicial. |
| `0002` | Un solo período vigente por universidad. |
| `0003` | Jornada de los programas. |
| `0004` | Cinco roles: franjas horarias (`section_meetings`), sesiones de clase (`class_sessions`, con relleno de las 2,7 M filas de asistencia existentes desde sus pares grupo-fecha), publicación y modalidad de grupos, publicación de evaluaciones, historial de notas, actividades, entregas y archivos, reuniones, valoraciones anónimas y recibos, conversaciones, mensajes, notificaciones, auditoría, reglas académicas configurables en `universities` y apertura de matrícula por período. |

`0004` se escribió con autogenerate y se corrigió a mano: el relleno de `attendance.session_id` (columna primero nula, luego `NOT NULL`) y la eliminación de las restricciones CHECK que autogenerate duplicaba para los enumerados (el mismo defecto que se corrigió en `0001`).
