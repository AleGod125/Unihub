# Configuración de Docker

UniHub corre con Docker Compose. Hay tres archivos en la raíz del repositorio:

| Archivo | Cuándo se usa | Qué define |
| --- | --- | --- |
| `compose.yaml` | Siempre | Servicios `db` y `api`, volumen `pgdata`, healthcheck, dependencias. Nombre del proyecto: `unihub`. |
| `compose.override.yaml` | Desarrollo. Docker Compose lo carga **automáticamente** con `docker compose up` (sin `-f`) | Publica puertos en `127.0.0.1`, monta `./backend` en `/app`, instala dependencias de desarrollo y arranca Flask con recarga automática. |
| `compose.prod.yaml` | Producción, siempre con `-f compose.yaml -f compose.prod.yaml` | `UNIHUB_ENV=production`, gunicorn (el `CMD` de la imagen), sin montar código y sin publicar la base de datos. |

La configuración viene de `.env` (copia de `.env.example`). Ningún archivo compose contiene secretos.

## Servicios

### `db` — PostgreSQL

- Imagen `postgres:17-alpine`.
- Variables: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` desde `.env`. Son obligatorias: si falta alguna, `docker compose` se detiene con el mensaje `Define POSTGRES_… en .env`. Zona horaria del contenedor: `TZ=America/Bogota`.
- Volúmenes:
  - `pgdata:/var/lib/postgresql/data` — los datos. Es un volumen con nombre; Docker lo crea como `unihub_pgdata`.
  - `./docker/postgres/init:/docker-entrypoint-initdb.d:ro` — scripts que PostgreSQL ejecuta **solo la primera vez**, cuando el volumen está vacío.
- Healthcheck: `pg_isready -U $POSTGRES_USER -d $POSTGRES_DB` cada 5 s, timeout 5 s, 10 reintentos. El servicio `api` no arranca hasta que `db` esté `healthy`.
- `restart: unless-stopped`.
- Puerto: en desarrollo `127.0.0.1:${POSTGRES_PUBLISHED_PORT:-5432}:5432`. En producción no se publica.

#### Script de inicialización

`docker/postgres/init/01-create-test-database.sh` crea una segunda base, `<POSTGRES_DB>_test` (por ejemplo `unihub_test`), con el mismo propietario. La usan las pruebas (`pytest`) para no tocar los datos reales.

Como solo se ejecuta al crear el volumen, si el volumen ya existía antes de que se agregara el script la base de pruebas no existirá. Créala a mano:

```bash
docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" -O "$POSTGRES_USER" "${POSTGRES_DB}_test"'
```

> Lo mismo aplica a `POSTGRES_USER`, `POSTGRES_PASSWORD` y `POSTGRES_DB`: la imagen de PostgreSQL solo los lee al crear el volumen. Cambiarlos después en `.env` **no** cambia el usuario ni la contraseña dentro de la base. Ver [base-de-datos.md](base-de-datos.md#cambiar-la-contraseña-de-postgresql).

### `api` — Flask

- Imagen construida desde `backend/Dockerfile`:
  - Base `python:3.12-slim`, instala `postgresql-client` (para `pg_isready` en el entrypoint).
  - Argumento `INSTALL_DEV` (por defecto `false`): con `true` instala `requirements-dev.txt` (agrega `pytest`); con `false`, solo `requirements.txt`. El override de desarrollo lo pone en `true`; la imagen de producción **no** trae pytest.
  - Corre como usuario sin privilegios `unihub` (uid 1000).
  - `FLASK_APP=wsgi.py`, expone el puerto `5000`.
  - `ENTRYPOINT ["./docker/entrypoint.sh"]`.
  - `CMD` por defecto: `gunicorn --bind 0.0.0.0:5000 --workers 3 --access-logfile - wsgi:app`.
- `env_file: .env` (todas las variables de `.env` llegan al contenedor) y además `POSTGRES_HOST=db`, `POSTGRES_PORT=5432` fijos: dentro de Docker la base siempre es el servicio `db` en el puerto interno 5432, sin importar el puerto publicado.
- `TZ=America/Bogota`, igual que la base: `date.today()` en la API (fecha por defecto de `seed-demo --as-of`, inicio de nombramientos) usa la fecha de Colombia.
- Healthcheck: un `python -c` con `urllib.request.urlopen('http://127.0.0.1:5000/api/v1/health', timeout=3)` cada 15 s, timeout 5 s, 5 reintentos y 20 s de gracia al arrancar (`start_period`). Como `/api/v1/health` ejecuta `SELECT 1`, el contenedor solo aparece `healthy` si la API responde **y** llega a la base. `docker compose ps` muestra `Up … (healthy)`.
- `depends_on: db (service_healthy)`, `restart: unless-stopped`.

En desarrollo (`compose.override.yaml`):

- `UNIHUB_ENV=development` (tiene prioridad sobre el valor de `.env`).
- Monta `./backend` en `/app`: los cambios de código se ven sin reconstruir la imagen.
- Comando: `flask run --host 0.0.0.0 --port 5000 --debug` (recarga automática y depurador).
- Puerto `127.0.0.1:${API_PUBLISHED_PORT:-5180}:5000`.

En producción (`compose.prod.yaml`):

- `UNIHUB_ENV=production`.
- Usa el `CMD` de la imagen (gunicorn, 3 workers) y el código copiado dentro de la imagen.
- Puerto `127.0.0.1:${API_PUBLISHED_PORT:-5180}:5000`, para que un proxy inverso del mismo servidor la alcance.

### Entrypoint (`backend/docker/entrypoint.sh`)

Se ejecuta cada vez que arranca un contenedor `api`, incluidos los de `docker compose run`:

1. Espera a PostgreSQL con `pg_isready -h ${POSTGRES_HOST:-db} -p ${POSTGRES_PORT:-5432} -U $POSTGRES_USER`, reintentando cada segundo.
2. Si `RUN_MIGRATIONS` no es `false` (por defecto `true`), ejecuta `flask db upgrade`: la base queda siempre en la última migración.
3. Ejecuta el comando recibido (`exec "$@"`): gunicorn, `flask run`, `pytest`, etc.

Usa `-e RUN_MIGRATIONS=false` cuando:

- generas una migración nueva (`flask db migrate`), porque no quieres aplicar nada antes de comparar;
- corres las pruebas con `UNIHUB_ENV=testing`: con esa variable el `upgrade` se aplicaría a la base `_test`, y las pruebas crean y borran sus propias tablas;
- haces un `downgrade` manual.

> Si en el futuro corres varias réplicas de `api`, todas intentarán `flask db upgrade` al arrancar. Con una sola réplica (la configuración actual) no hay problema; con varias, aplica las migraciones a mano y arranca las réplicas con `RUN_MIGRATIONS=false`.

## Comandos habituales

Todos se ejecutan desde la raíz del repositorio.

### Desarrollo

```bash
docker compose up -d --build        # construye y arranca db + api en segundo plano
docker compose ps                   # estado (db y api deben decir "healthy")
docker compose logs -f api          # logs de la API (Ctrl+C para salir)
docker compose logs -f db           # logs de PostgreSQL
docker compose restart api          # reinicia la API (vuelve a aplicar migraciones)
docker compose exec api flask unihub --help   # comandos administrativos
docker compose exec api sh          # shell dentro del contenedor
docker compose stop                 # detiene sin borrar nada
docker compose down                 # detiene y elimina contenedores y red; los datos (volumen) se conservan
```

Pruebas del backend (usan la base `<POSTGRES_DB>_test`):

```bash
docker compose run --rm -e RUN_MIGRATIONS=false -e UNIHUB_ENV=testing api pytest
```

Reconstruir la imagen después de cambiar `requirements*.txt` o el `Dockerfile`:

```bash
docker compose build api && docker compose up -d api
```

### Producción

```bash
docker compose -f compose.yaml -f compose.prod.yaml up -d --build
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml logs -f api
docker compose -f compose.yaml -f compose.prod.yaml exec api flask db current
```

Para no repetir los `-f` (y, sobre todo, para que nadie arranque por error el modo desarrollo en el servidor, que cargaría `compose.override.yaml` con depurador y código montado), define en el `.env` del servidor:

```bash
COMPOSE_FILE=compose.yaml:compose.prod.yaml
```

Docker Compose lee `COMPOSE_FILE` del `.env` del directorio del proyecto; desde ese momento `docker compose up -d`, `ps`, `logs`, `exec`, etc. usan los dos archivos de producción.

### `docker compose down -v`: borra los datos

```bash
docker compose down -v   # ¡PELIGRO!
```

La opción `-v` elimina también el volumen `pgdata`, es decir, **toda la base de datos** (institución, usuarios, notas, finanzas) y la base de pruebas. No hay papelera. Úsalo solo si de verdad quieres empezar de cero y, antes, saca un respaldo:

```bash
scripts/db/backup.sh
docker compose down -v
```

Al volver a ejecutar `docker compose up -d`, PostgreSQL crea un volumen vacío, corre el script de inicialización (base `_test`) y el entrypoint de la API aplica las migraciones sobre una base vacía.

## Dónde vive cada cosa

```
compose.yaml                         servicios base
compose.override.yaml                ajustes de desarrollo (automático)
compose.prod.yaml                    ajustes de producción (con -f)
.env.example → .env                  configuración (ver variables-de-entorno.md)
docker/postgres/init/                scripts de primera inicialización de PostgreSQL
backend/Dockerfile                   imagen de la API
backend/docker/entrypoint.sh         espera a la base + migraciones + comando
backend/migrations/                  migraciones Alembic
scripts/db/backup.sh, restore.sh     respaldo y restauración
backups/                             respaldos locales (ignorado por git)
```
