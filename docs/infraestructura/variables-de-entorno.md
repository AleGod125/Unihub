# Variables de entorno

UniHub se configura con un archivo `.env` en la raíz del repositorio, copiado de `.env.example`:

```bash
cp .env.example .env
```

- `.env` está en `.gitignore`: **nunca** lo subas al repositorio ni lo pegues en chats o tickets.
- Docker Compose lo usa dos veces: para interpolar `${…}` en los archivos compose y como `env_file` del servicio `api` (todas sus variables llegan al contenedor).
- La API lee las variables en `backend/app/config.py` al arrancar. Si cambias `.env`, reinicia: `docker compose up -d` (recrea el contenedor si cambió la configuración) o `docker compose restart api`.

## Generar secretos

Para `SECRET_KEY` y `POSTGRES_PASSWORD` usa valores largos y aleatorios, uno distinto para cada variable y para cada servidor:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
# alternativa sin Python:
openssl rand -base64 48 | tr -d '\n/+=' ; echo
```

`token_urlsafe` solo produce letras, números, `-` y `_`, así que el valor no necesita comillas en `.env` y no rompe la URL de conexión (de todas formas `config.py` escapa la contraseña con `quote_plus`).

## Referencia

| Variable | Valor en `.env.example` | Obligatoria | Qué hace |
| --- | --- | --- | --- |
| `UNIHUB_ENV` | `development` | No | Clase de configuración: `development` (DEBUG), `production` o `testing`. Un valor desconocido usa `development`. **Ojo:** `compose.override.yaml` la fija en `development` y `compose.prod.yaml` en `production`, por encima de lo que diga `.env`. `testing` se pasa a mano al correr pruebas. |
| `SECRET_KEY` | *(vacía)* | **Sí** | La API se niega a arrancar si está vacía (`RuntimeError: SECRET_KEY no está definida`). Hoy las sesiones no se firman con ella (son tokens aleatorios guardados en la base), pero Flask la exige y cualquier extensión futura que firme datos la usará: trátala como secreto. En `testing` se ignora y se usa `test-secret`. |
| `POSTGRES_USER` | `unihub` | **Sí** | Usuario de PostgreSQL. Lo usan el contenedor `db` (al crear el volumen), la API y los scripts de respaldo. |
| `POSTGRES_PASSWORD` | *(vacía)* | **Sí** | Contraseña de ese usuario. Docker Compose no arranca si falta. Solo se aplica al crear el volumen por primera vez. |
| `POSTGRES_DB` | `unihub` | **Sí** | Nombre de la base principal. Las pruebas usan `<POSTGRES_DB>_test`. |
| `POSTGRES_HOST` | `db` | No | Host de PostgreSQL visto desde la API. En Docker, `compose.yaml` lo fuerza a `db` de todas formas. Por defecto en código: `localhost`. |
| `POSTGRES_PORT` | `5432` | No | Puerto de PostgreSQL visto desde la API. En Docker, `compose.yaml` lo fuerza a `5432` (puerto interno). |
| `DATABASE_URL` | *(comentada)* | No | URL completa SQLAlchemy, p. ej. `postgresql+psycopg://usuario:clave@host:5432/base`. Si se define, reemplaza las cinco anteriores **para la API**. Útil con una base administrada (RDS, Cloud SQL…). No afecta a las pruebas (ver más abajo) ni al contenedor `db`. |
| `POSTGRES_PUBLISHED_PORT` | `5432` | No | Puerto del anfitrión (solo `127.0.0.1`) donde se publica PostgreSQL en desarrollo. Si el 5432 está ocupado usa otro (la máquina de desarrollo original usa `5433`). En producción no se usa. |
| `API_PUBLISHED_PORT` | `5180` | No | Puerto del anfitrión (solo `127.0.0.1`) donde se publica la API, en desarrollo y producción. Se evita `5000` porque macOS lo usa para AirPlay (y en la máquina de desarrollo original el `5050` lo ocupa otro proyecto). Si lo cambias, cambia también `frontend/proxy.conf.json` y la configuración del proxy inverso. |
| `SESSION_COOKIE_SECURE` | `false` | No | Marca las cookies `unihub_session` y `unihub_csrf` como `Secure` (solo viajan por HTTPS). **`true` en producción.** Con `true` y sin HTTPS, el navegador descarta las cookies y nadie puede iniciar sesión. |
| `SESSION_TTL_HOURS` | `12` | No | Horas de vida de una sesión desde que se inicia (no se renueva con la actividad). |
| `ACTIVATION_CODE_REQUIRED` | `true` | No | Si es `true`, el primer ingreso exige el código de activación además de elegir contraseña. **Déjalo en `true` en producción**: los correos institucionales son predecibles y, sin código, cualquiera que adivine el correo de una cuenta pendiente podría tomarla. Ver [seguridad-y-permisos.md](seguridad-y-permisos.md). |
| `ACTIVATION_CODE_TTL_DAYS` | `30` | No | Días de validez de un código de activación desde que se emite. |
| `MAX_FAILED_LOGINS` | `5` | No | Intentos fallidos seguidos (contraseña o código) antes de bloquear la cuenta. |
| `LOCKOUT_MINUTES` | `15` | No | Minutos de bloqueo temporal. |
| `TRUSTED_PROXIES` | `0` | No | Número de proxies inversos delante de la API. Con `0` (acceso directo) no hace nada. Con `N > 0`, la API envuelve la aplicación en `werkzeug.middleware.proxy_fix.ProxyFix(x_for=N, x_proto=N, x_host=N)`: confía en las cabeceras `X-Forwarded-For`, `X-Forwarded-Proto` y `X-Forwarded-Host` de esos N saltos, de modo que la IP guardada en `user_sessions.ip_address` es la del usuario real y la API sabe que la petición original fue HTTPS. **`1` detrás de Caddy o Nginx.** No lo pongas mayor que el número real de proxies: un cliente podría falsificar su IP. |
| `RUN_MIGRATIONS` | *(comentada; `true`)* | No | La lee `backend/docker/entrypoint.sh`: con `false`, el contenedor `api` arranca sin ejecutar `flask db upgrade`. Normalmente no se pone en `.env` sino en comandos puntuales: `docker compose run --rm -e RUN_MIGRATIONS=false api …`. |
| `UPLOAD_ROOT` | *(no definida)* | No | Carpeta privada donde la API guarda los archivos de actividades y entregas. Por defecto `backend/instance/uploads` (en desarrollo persiste por el montaje del código). `compose.prod.yaml` la fija en `/data/uploads`, sobre el volumen con nombre `uploads`, para que sobreviva a reconstruir el contenedor. **Respáldala** junto con la base (ver [backups.md](backups.md)). Nunca la sirvas directamente con el proxy: las descargas pasan por `GET /api/v1/files/<id>`, que autoriza cada una. |
| `MAX_CONTENT_LENGTH_MB` | *(no definida; 24)* | No | Tamaño máximo de una petición en MB. Debe superar el límite por archivo de la universidad (`universities.max_upload_mb`, 20 MB) y el tamaño de cada parte de la carga masiva. |
| `TEST_DATABASE_URL` | *(comentada)* | No | URL completa de la base de pruebas (`TestingConfig`). Si no existe, se construye con las variables `POSTGRES_*` y el nombre `<POSTGRES_DB>_test`. `DATABASE_URL` **no** se usa en pruebas. |

Valores booleanos: `1`, `true`, `yes`, `si`, `sí` (sin importar mayúsculas) significan verdadero; cualquier otro valor, falso. Si la variable no existe se usa el valor por defecto del código, que coincide con el de `.env.example`.

Valores enteros: si la variable está vacía se usa el valor por defecto; si no es un número, la API no arranca.

## Variables fuera de `.env`

Existen en Docker y conviene conocerlas:

| Variable | Dónde | Qué hace |
| --- | --- | --- |
| `FLASK_APP` | `backend/Dockerfile` | `wsgi.py`, para que funcionen `flask db …` y `flask unihub …`. |
| `INSTALL_DEV` | argumento de construcción del `Dockerfile` | `true` instala `pytest`. Solo lo activa `compose.override.yaml`. |
| `TZ` | `compose.yaml` (servicios `db` y `api`) | `America/Bogota` en los dos contenedores. Las fechas con hora se guardan con zona horaria (`timestamptz`). |
| `COMPOSE_FILE` | Docker Compose | Opcional en el `.env` del servidor de producción: `compose.yaml:compose.prod.yaml`. Ver [configuracion-docker.md](configuracion-docker.md#producción). |

## Qué cambiar en producción

| Variable | Valor en producción |
| --- | --- |
| `SECRET_KEY` | Nuevo, aleatorio, ≥ 48 caracteres. Nunca reutilices el de desarrollo. |
| `POSTGRES_PASSWORD` | Nueva, aleatoria, ≥ 32 caracteres. Defínela **antes** del primer `up`, porque solo se aplica al crear el volumen. |
| `SESSION_COOKIE_SECURE` | `true` (exige HTTPS delante de la API). |
| `TRUSTED_PROXIES` | `1` con un proxy inverso (Caddy o Nginx) en el mismo servidor. Si además hay un balanceador de la nube delante del proxy, `2`. |
| `ACTIVATION_CODE_REQUIRED` | `true`. |
| `UNIHUB_ENV` | `production` (lo fija `compose.prod.yaml`; ponlo también en `.env` por claridad). |
| `POSTGRES_PUBLISHED_PORT` | Sin efecto en producción (la base no se publica). |
| `COMPOSE_FILE` | `compose.yaml:compose.prod.yaml` (recomendado). |

Revisa además `SESSION_TTL_HOURS`, `MAX_FAILED_LOGINS` y `LOCKOUT_MINUTES` según la política de la institución.

## Ejemplo de `.env` de producción

Los valores entre `<…>` se reemplazan; no copies nada de un `.env` existente.

```bash
UNIHUB_ENV=production
SECRET_KEY=<salida de secrets.token_urlsafe(48)>

POSTGRES_USER=unihub
POSTGRES_PASSWORD=<otra salida de secrets.token_urlsafe(48)>
POSTGRES_DB=unihub
POSTGRES_HOST=db
POSTGRES_PORT=5432

POSTGRES_PUBLISHED_PORT=5432
API_PUBLISHED_PORT=5180

SESSION_COOKIE_SECURE=true
SESSION_TTL_HOURS=12
ACTIVATION_CODE_REQUIRED=true
ACTIVATION_CODE_TTL_DAYS=30
MAX_FAILED_LOGINS=5
LOCKOUT_MINUTES=15

TRUSTED_PROXIES=1
COMPOSE_FILE=compose.yaml:compose.prod.yaml
```

Protege el archivo en el servidor:

```bash
chmod 600 .env
```
