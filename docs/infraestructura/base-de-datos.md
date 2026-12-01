# Base de datos

UniHub usa **PostgreSQL 17** (`postgres:17-alpine`) en el servicio `db` de Docker Compose. Los datos viven en el volumen `pgdata` (en Docker aparece como `unihub_pgdata`).

## Cómo está configurada

| Aspecto | Valor |
| --- | --- |
| Usuario / contraseña / base | `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` de `.env` (por defecto `unihub` / *(la tuya)* / `unihub`). |
| Base de pruebas | `<POSTGRES_DB>_test`, creada por `docker/postgres/init/01-create-test-database.sh` al inicializar el volumen. |
| Zona horaria del servidor | `America/Bogota`. Las columnas de fecha y hora son `timestamptz`; las fechas académicas son `date`. |
| Conexión desde la API | `postgresql+psycopg://USER:PASS@db:5432/DB` (driver psycopg 3), o `DATABASE_URL` si está definida. Pool con `pool_pre_ping` para recuperar conexiones caídas. |
| Acceso desde el anfitrión | Solo en desarrollo: `127.0.0.1:${POSTGRES_PUBLISHED_PORT}`. En producción no hay puerto publicado. |
| Esquema | Lo crean las migraciones de Alembic (`backend/migrations`), nunca a mano. Ver [migraciones.md](migraciones.md) y [modelo-de-datos.md](modelo-de-datos.md). |
| Autenticación dentro del contenedor | La imagen oficial confía en las conexiones por socket local; por eso `docker compose exec db psql …` no pide contraseña. Las conexiones por red (la API, tu cliente en el anfitrión) sí la piden. |

## Iniciar y detener

```bash
docker compose up -d db          # solo la base
docker compose ps db             # espera a ver "healthy"
docker compose logs -f db
docker compose stop db
```

`docker compose up -d` (sin nombre de servicio) arranca la base y la API; la API espera a que la base esté sana y aplica las migraciones.

## Conectarse con `psql`

Dentro del contenedor (no necesitas saber la contraseña ni tener `psql` instalado). Las comillas simples hacen que las variables se expandan dentro del contenedor, así no se escriben valores en tu terminal:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Una consulta suelta:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM students"'
```

Comandos útiles dentro de `psql`:

```
\l                      bases de datos
\dt                     tablas
\d+ students            columnas, índices y restricciones de una tabla
SELECT * FROM alembic_version;   migración aplicada
\q                      salir
```

Desde el anfitrión, en desarrollo, con un cliente gráfico (DBeaver, TablePlus, pgAdmin) o `psql` local:

```
Host: 127.0.0.1
Puerto: el valor de POSTGRES_PUBLISHED_PORT (5432 por defecto; 5433 en la máquina de desarrollo original)
Usuario / base: POSTGRES_USER / POSTGRES_DB
Contraseña: POSTGRES_PASSWORD
```

## Crear la base

En una instalación nueva no hay que hacer nada a mano:

1. `docker compose up -d` crea el volumen, la base `POSTGRES_DB` y la base `_test`.
2. El entrypoint de la API ejecuta `flask db upgrade` y crea todas las tablas.
3. Cargas la institución con `flask unihub setup-university` (ver [datos-sinteticos.md](datos-sinteticos.md) y [despliegue-y-migracion.md](despliegue-y-migracion.md)).

Comprueba la migración aplicada:

```bash
docker compose exec api flask db current      # debe terminar en "(head)"
```

## Recrear la base

Todas estas opciones **borran datos**. Saca antes un respaldo:

```bash
scripts/db/backup.sh
```

### Opción A — Borrar el volumen (empezar de cero absoluto)

Elimina la base principal, la de pruebas y cualquier otra base del servidor.

```bash
docker compose down -v
docker compose up -d
```

Útil cuando además quieres cambiar `POSTGRES_USER`, `POSTGRES_PASSWORD` o `POSTGRES_DB`, porque solo se aplican al crear el volumen.

### Opción B — Reconstruir el esquema con migraciones

Conserva el volumen, el usuario y la base `_test`; borra y vuelve a crear todas las tablas de la base principal.

```bash
docker compose exec api flask db downgrade base   # elimina todas las tablas (deja alembic_version vacía)
docker compose exec api flask db upgrade          # vuelve a crearlas vacías
```

Este camino además verifica que las funciones `downgrade()` de las migraciones funcionan.

### Opción C — Borrar y crear solo la base principal

```bash
docker compose stop api
docker compose exec db sh -c 'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" -O "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose start api                          # el entrypoint aplica las migraciones
```

Después de cualquiera de las tres, la base está vacía: vuelve a ejecutar `setup-university` (y `seed-demo` si es un entorno de demostración), o restaura un respaldo con `scripts/db/restore.sh` (ver [backups.md](backups.md)).

## Base de pruebas

- Nombre: `<POSTGRES_DB>_test` (con la configuración por defecto, `unihub_test`). Se puede apuntar a otra con `TEST_DATABASE_URL`.
- Las pruebas **no** usan migraciones: `backend/tests/conftest.py` hace `db.drop_all()` + `db.create_all()` al empezar, vacía todas las tablas (`TRUNCATE … CASCADE`) después de cada prueba y borra las tablas al terminar. Nunca guardes nada importante en esa base.
- Correr las pruebas:

```bash
docker compose run --rm -e RUN_MIGRATIONS=false -e UNIHUB_ENV=testing api pytest
```

`RUN_MIGRATIONS=false` evita que el entrypoint aplique migraciones sobre la base de pruebas antes de que `pytest` cree sus propias tablas.

Si la base de pruebas no existe (volumen anterior al script de inicialización):

```bash
docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" -O "$POSTGRES_USER" "${POSTGRES_DB}_test"'
```

## Cambiar la contraseña de PostgreSQL

Editar `POSTGRES_PASSWORD` en `.env` no basta si el volumen ya existe. Cambia la contraseña dentro de la base y luego en `.env`, en ese orden:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d postgres -c "\password $POSTGRES_USER"'
# escribe la nueva contraseña dos veces (no queda en el historial de la terminal)
# luego actualiza POSTGRES_PASSWORD en .env con el mismo valor y:
docker compose up -d api
```

## Tamaño y mantenimiento

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT pg_size_pretty(pg_database_size(current_database()))"'
docker system df -v | grep pgdata
```

PostgreSQL ejecuta `autovacuum` por defecto; no hay tareas de mantenimiento programadas en UniHub.

La tabla `user_sessions` acumula sesiones vencidas o cerradas: UniHub no las borra. Puedes limpiarlas de vez en cuando (no afecta a nadie con sesión vigente):

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "DELETE FROM user_sessions WHERE expires_at < now() - interval '"'"'30 days'"'"' OR revoked_at < now() - interval '"'"'30 days'"'"'"'
```
