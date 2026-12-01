# Infraestructura de UniHub

Esta carpeta reúne todo lo que necesitas para operar UniHub o llevarlo a otro servidor sin depender de lo que "solo sabe el código". Cada documento se lee por separado y trae comandos listos para copiar.

| Documento | Para qué sirve |
| --- | --- |
| [configuracion-docker.md](configuracion-docker.md) | Servicios, volúmenes, healthcheck, archivos compose de desarrollo y producción, entrypoint y comandos del día a día. |
| [variables-de-entorno.md](variables-de-entorno.md) | Todas las variables de `.env`: qué hacen, valores por defecto, cuáles son obligatorias y cuáles cambiar en producción. |
| [base-de-datos.md](base-de-datos.md) | PostgreSQL: arranque, conexión con `psql`, crear y recrear la base, base de pruebas. |
| [migraciones.md](migraciones.md) | Flujo con Flask-Migrate/Alembic: crear, revisar, aplicar y revertir migraciones. |
| [backups.md](backups.md) | Copias de seguridad y restauración con `scripts/db/backup.sh` y `scripts/db/restore.sh`. |
| [modelo-de-datos.md](modelo-de-datos.md) | Las tablas, sus restricciones y relaciones, con diagrama entidad-relación. |
| [roles-y-operacion-academica.md](roles-y-operacion-academica.md) | Los cinco espacios (rector, decano, director, profesor, estudiante): permisos, oferta y horarios, matrícula transaccional, notas, asistencia, actividades, archivos, valoraciones anónimas, alertas, mensajes, notificaciones e integraciones pendientes. |
| [seguridad-y-permisos.md](seguridad-y-permisos.md) | Correo institucional, activación, contraseñas, sesiones, CSRF, roles, permisos y alcance. |
| [metricas.md](metricas.md) | Definición exacta de cada indicador académico y financiero. |
| [api.md](api.md) | Todos los endpoints con método, ruta, permiso, parámetros y respuesta. |
| [datos-sinteticos.md](datos-sinteticos.md) | Qué generan `setup-university` y `seed-demo`, cómo funciona la simulación y la investigación de matrículas. |
| [despliegue-y-migracion.md](despliegue-y-migracion.md) | Paso a paso para desplegar en un servidor nuevo o mudar UniHub, con lista de verificación. |

## Arquitectura

```mermaid
flowchart LR
    subgraph Navegador
        A[Angular<br/>SPA]
    end

    subgraph Anfitrión
        D["ng serve :4200<br/>(solo desarrollo)<br/>proxy /api → 127.0.0.1:5180"]
        P["Proxy inverso HTTPS<br/>Caddy / Nginx<br/>(solo producción)"]
    end

    subgraph "Docker Compose · proyecto unihub"
        API["api<br/>Flask (dev) / gunicorn (prod)<br/>escucha en :5000"]
        DB[("db<br/>PostgreSQL 17<br/>:5432")]
        V[(volumen pgdata)]
    end

    A -- desarrollo --> D
    A -- producción --> P
    D -- "/api/*" --> API
    P -- "/api/*" --> API
    API -- "SQLAlchemy + psycopg<br/>host db:5432" --> DB
    DB --- V
```

Versión en texto:

```
Navegador (Angular)
   │  desarrollo: http://localhost:4200  ── ng serve, proxy /api ──┐
   │  producción: https://tu-dominio     ── proxy inverso HTTPS ───┤
   │                                                               ▼
   │                                   127.0.0.1:${API_PUBLISHED_PORT} (5180)
   │                                                               │
   │                                     contenedor api :5000 (Flask / gunicorn)
   │                                                               │ red interna de Docker
   │                                                               ▼
   │                                     contenedor db :5432 (PostgreSQL 17, volumen pgdata)
   │                                                               ▲
   └─ solo desarrollo: 127.0.0.1:${POSTGRES_PUBLISHED_PORT} ───────┘ (psql, DBeaver…)
```

### Puertos

| Qué | Dentro de Docker | Publicado en el anfitrión | Notas |
| --- | --- | --- | --- |
| PostgreSQL (`db`) | `5432` | `127.0.0.1:${POSTGRES_PUBLISHED_PORT}` (solo desarrollo) | `.env.example` trae `5432`. En la máquina de desarrollo original el `.env` local usa `5433` porque el 5432 ya estaba ocupado. En producción la base **no** se publica. |
| API Flask (`api`) | `5000` | `127.0.0.1:${API_PUBLISHED_PORT}` (por defecto `5180`; también en el `.env` local) | Se evita el `5000` en el anfitrión porque macOS lo usa para AirPlay Receiver, y el `5050` porque en la máquina de desarrollo original lo ocupa otro proyecto. |
| Servidor de desarrollo Angular | — | `localhost:4200` | `frontend/proxy.conf.json` reenvía `/api` a `http://127.0.0.1:5180`. Si cambias `API_PUBLISHED_PORT`, cambia también ese archivo. |

Todos los puertos se publican solo en `127.0.0.1`: nada queda expuesto a la red sin un proxy delante.

### Piezas

- **Frontend**: Angular (`frontend/`). La API se consume en la ruta relativa `/api/v1` (`frontend/src/app/core/config/api.config.ts`), por eso frontend y API deben servirse desde el **mismo origen** (mismo dominio). No hay CORS configurado en el backend.
- **Backend**: Python 3.12 + Flask 3 (`backend/`), SQLAlchemy 2, Flask-Migrate (Alembic), pydantic 2 para validar peticiones, gunicorn en producción. API REST versionada en `/api/v1`.
- **Base de datos**: PostgreSQL 17 (imagen `postgres:17-alpine`), datos en el volumen Docker `pgdata`.

## Arranque rápido (desarrollo)

```bash
cp .env.example .env
# Rellena SECRET_KEY y POSTGRES_PASSWORD (ver variables-de-entorno.md):
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

docker compose up -d --build            # db + api; el entrypoint aplica las migraciones
docker compose ps                       # db y api deben aparecer "healthy"
curl http://127.0.0.1:5180/api/v1/health

docker compose exec api flask unihub setup-university \
  --name "Corporación Universitaria Latinoamericana" --short-name CUL \
  --domain cul.edu.co --city Barranquilla \
  --rector-given-names "Nombre" --rector-first-surname "Apellido" \
  --rector-document 1234567890
docker compose exec api flask unihub seed-demo --domain cul.edu.co   # solo desarrollo/demos

cd frontend && npm install && npm start  # http://localhost:4200
```

## Limitaciones conocidas

Comportamientos actuales del código que conviene tener presentes (no son fallas de configuración):

- **`SECRET_KEY` hoy no protege nada.** Es obligatoria (la API no arranca sin ella), pero las sesiones son tokens aleatorios guardados en la base, no cookies firmadas. Trátala igual como secreto: cualquier función futura que firme datos la usará. Ver [variables-de-entorno.md](variables-de-entorno.md).
- **Las sesiones vencidas o cerradas no se borran solas.** `user_sessions` crece con el tiempo; hay un comando de limpieza en [base-de-datos.md](base-de-datos.md#tamaño-y-mantenimiento).
- **Base de datos administrada.** `DATABASE_URL` permite apuntar la API a una base externa, pero `compose.yaml` siempre levanta `db`, `api` depende de él y el entrypoint espera a `db:5432`. Usar RDS, Cloud SQL o similar requiere un archivo compose adicional. Ver [despliegue-y-migracion.md](despliegue-y-migracion.md#base-de-datos-administrada-nube).
- **Programas inactivos en el detalle de facultad.** `GET /metrics/faculties/<id>` devuelve en `programs` todos los programas de la facultad, incluidos los inactivos, mientras que `programCount` y los totales de estructura solo cuentan los activos.
