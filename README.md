# UniHub

Plataforma centralizada de gestión académica y estudiantil para universidades.

```
UniHub/
├── frontend/   Angular (landing, acceso y entornos por rol)
├── backend/    Python + Flask (API REST versionada en /api/v1)
├── docker/     inicialización de PostgreSQL
├── scripts/db/ respaldo y restauración de la base de datos
└── docs/infraestructura/  documentación de operación y despliegue
```

**Documentación completa de infraestructura:** [docs/infraestructura/README.md](docs/infraestructura/README.md) (Docker, variables de entorno, base de datos, migraciones, respaldos, modelo de datos, seguridad y permisos, roles y operación académica, métricas, API, datos sintéticos y despliegue).

## Requisitos

- Docker con el plugin Compose (Docker Desktop en macOS/Windows).
- Node.js y npm para el frontend.

## Backend y base de datos (Docker)

```bash
cp .env.example .env
# Rellena SECRET_KEY y POSTGRES_PASSWORD con valores aleatorios:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

docker compose up -d --build        # PostgreSQL + API; aplica las migraciones al arrancar
docker compose ps                   # db y api deben aparecer "healthy"
curl http://127.0.0.1:5180/api/v1/health
```

- API: `http://127.0.0.1:5180` (variable `API_PUBLISHED_PORT`; se evitan el 5000, que usa AirPlay en macOS, y el 5050, ocupado por otro proyecto en la máquina original).
- PostgreSQL: `127.0.0.1:${POSTGRES_PUBLISHED_PORT}` (5432 por defecto; el `.env` de la máquina de desarrollo original usa 5433).

Crear la institución y su rector (imprime el código de activación del rector una sola vez):

```bash
docker compose exec api flask unihub setup-university \
  --name "Corporación Universitaria Latinoamericana" --short-name CUL \
  --domain cul.edu.co --city Barranquilla \
  --rector-given-names "Nombres" --rector-first-surname "Apellido" \
  --rector-document 1234567890
```

Datos sintéticos para desarrollo y demos (personas ficticias; nunca en producción):

```bash
docker compose exec api flask unihub seed-demo --domain cul.edu.co
```

Con `--students 19800 --reset` se genera la universidad completa de prueba (unos 3 minutos). Todas las cuentas nacen pendientes; para entrar con una: `flask unihub issue-activation-code <correo>` y usar el código en `/acceso`.

### Los cinco espacios

| Rol | Ruta | Qué hace |
| --- | --- | --- |
| Rector | `/rectoria` | Institución completa, facultades, programas, finanzas, carga masiva, períodos y apertura de matrícula, alertas, mensajes y anuncios. |
| Decano | `/decanato` | Su facultad: programas, directores, profesores, estudiantes, alertas y anuncios. |
| Director | `/direccion` | Su programa: oferta académica con horarios y detección de choques, pénsum, profesores, estudiantes y alertas. |
| Profesor | `/docencia` | Sus grupos: notas con historial, asistencia por sesión, actividades y entregas, reuniones y canal del grupo. |
| Estudiante | `/estudiante` | Horario, matrícula con vista previa en vivo, asignaturas, entregas, historial, valoración anónima de profesores y mensajes. |

Detalle de reglas y permisos: [docs/infraestructura/roles-y-operacion-academica.md](docs/infraestructura/roles-y-operacion-academica.md).

Pruebas del backend (usan la base `<POSTGRES_DB>_test`):

```bash
docker compose run --rm -e RUN_MIGRATIONS=false -e UNIHUB_ENV=testing api pytest
```

Otros comandos: `docker compose logs -f api`, `docker compose exec api flask unihub --help`, `scripts/db/backup.sh`. Producción: `docker compose -f compose.yaml -f compose.prod.yaml up -d --build` (ver [despliegue](docs/infraestructura/despliegue-y-migracion.md)).

Estructura del backend:

```
backend/app/
├── __init__.py   create_app(): fábrica de la aplicación
├── config.py     configuración por entorno (UNIHUB_ENV) desde .env
├── models/       tablas (SQLAlchemy)
├── routes/       endpoints REST por dominio, montados en /api/v1
├── services/     reglas de negocio y métricas, separadas de HTTP
├── auth/         sesiones, CSRF, permisos por rol y alcance
├── schemas/      validación de peticiones (pydantic)
├── cli/          comandos `flask unihub …`
├── seed/         generador de datos sintéticos
└── core/errors.py  errores JSON uniformes
backend/migrations/  migraciones Alembic
```

Endpoints: ver [docs/infraestructura/api.md](docs/infraestructura/api.md).

## Frontend (Angular)

```bash
cd frontend
npm install
npm start                             # http://localhost:4200 (proxy /api → 127.0.0.1:5180)
npm run build                         # salida en frontend/dist/frontend/browser
```

El proxy de desarrollo está en `frontend/proxy.conf.json`; si cambias `API_PUBLISHED_PORT`, actualízalo.

Estructura:

```
frontend/src/app/
├── core/       configuración de la API, acceso, sesión y servicios
├── shared/     componentes y utilidades reutilizables (ui, motion, format)
├── layout/     marcos de página: público y de la aplicación
└── features/   landing, acceso y áreas por rol
```

Rutas públicas:

| Ruta      | Qué es            |
| --------- | ----------------- |
| `/`       | Landing de UniHub |
| `/acceso` | Acceso con correo institucional |

Los tokens de diseño están en `frontend/src/styles/_tokens.scss`.
