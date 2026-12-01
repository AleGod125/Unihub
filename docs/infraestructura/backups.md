# Copias de seguridad y restauración

UniHub trae dos scripts POSIX (`sh`) en `scripts/db/`:

| Script | Qué hace |
| --- | --- |
| `scripts/db/backup.sh [BASE]` | `pg_dump` en formato custom de la base (por defecto `POSTGRES_DB`) a `backups/<base>_<AAAAMMDD-HHMMSS>.dump`, y verifica que el archivo se pueda leer. |
| `scripts/db/restore.sh ARCHIVO BASE [--create] [--yes]` | `pg_restore --clean --if-exists --no-owner --no-privileges --single-transaction` del archivo en la base elegida. |

Ambos:

- se ejecutan desde cualquier carpeta (localizan la raíz del repositorio solos);
- leen solo `POSTGRES_USER` y `POSTGRES_DB` de `.env` (nunca leen ni muestran la contraseña); si esas variables existen en tu entorno, tienen prioridad;
- corren `pg_dump`/`pg_restore` **dentro** del contenedor `db` con `docker compose exec -T db …`, así que no necesitas PostgreSQL instalado en el anfitrión y la versión de las herramientas siempre coincide con la del servidor (17);
- exigen que el servicio `db` esté en ejecución (`docker compose up -d db`);
- respetan `COMPOSE_FILE` si está definido (en `.env` o en el entorno), así que funcionan igual en producción.

`backups/` está en `.gitignore`. El script crea la carpeta con permisos `700` y los archivos con `600`: contienen datos personales y hashes de contraseñas, trátalos como información sensible.

## Hacer un respaldo

```bash
scripts/db/backup.sh
```

Salida esperada:

```
Respaldando la base unihub...
Respaldo listo: /ruta/a/UniHub/backups/unihub_20261001-224751.dump (3.7M, 22 tablas con datos)
```

Detalles:

- Formato custom (`--format=custom --compress=6`): comprimido, permite restaurar en otra base y con `pg_restore` selectivo.
- Incluye esquema, datos y la tabla `alembic_version`, así que la base restaurada sabe en qué migración está.
- El volcado se escribe primero como `.dump.partial` y solo se renombra si `pg_dump` terminó bien y `pg_restore --list` puede leer el archivo y encuentra datos de tablas. Un respaldo fallido nunca queda con nombre de respaldo válido.
- `pg_dump` toma una foto consistente sin detener la API.

Otras opciones:

```bash
scripts/db/backup.sh unihub_test                 # respaldar otra base del mismo servidor
BACKUP_DIR=/srv/respaldos scripts/db/backup.sh   # otra carpeta de destino
ENV_FILE=/ruta/.env scripts/db/backup.sh         # otro archivo .env
scripts/db/backup.sh --help
```

## Restaurar

```bash
scripts/db/restore.sh ARCHIVO.dump BASE_DESTINO [--create] [--yes]
```

- `BASE_DESTINO` es obligatorio: el script nunca adivina dónde restaurar.
- Si la base no existe, falla, a menos que pases `--create` (la crea con propietario `POSTGRES_USER`).
- Antes de tocar nada comprueba que el archivo sea un respaldo válido.
- `--clean --if-exists`: borra los objetos que existan en el destino antes de recrearlos.
- `--no-owner --no-privileges`: los objetos quedan a nombre de `POSTGRES_USER` del servidor de destino, aunque el respaldo venga de un servidor con otro usuario.
- `--single-transaction`: todo o nada. Si algo falla, la base destino queda exactamente como estaba.
- Si el destino es la base principal (`POSTGRES_DB`), pide escribir su nombre para confirmar (o `--yes` para automatizar).
- Al terminar muestra la migración de la base restaurada.

### Probar un respaldo sin tocar la base real

Restaura en una base temporal, revisa y bórrala:

```bash
ARCHIVO=$(ls -t backups/*.dump | head -n 1)
scripts/db/restore.sh "$ARCHIVO" unihub_restore_check --create
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d unihub_restore_check -c "SELECT count(*) FROM students"'
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE unihub_restore_check"'
```

### Restaurar sobre la base principal

Reemplaza todos los datos actuales por los del respaldo. Detén la API para que no haya conexiones abiertas durante la restauración:

```bash
scripts/db/backup.sh                                  # respaldo de lo que hay ahora, por si acaso
docker compose stop api
scripts/db/restore.sh backups/unihub_20261001-224751.dump unihub
docker compose start api                              # el entrypoint aplica migraciones pendientes
curl http://127.0.0.1:5180/api/v1/health
```

Si el respaldo es de una versión anterior del código, al arrancar la API el entrypoint ejecuta `flask db upgrade` y lleva el esquema a la versión actual. Si el respaldo es de una versión **más nueva** que el código desplegado, la API no tendrá esas migraciones: despliega primero el código correspondiente.

Las sesiones (`user_sessions`) viajan dentro del respaldo: quien tenía sesión abierta en el momento del respaldo y conserva la cookie seguirá dentro hasta que venza. Si restauras en un servidor nuevo y quieres obligar a todos a volver a entrar:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "UPDATE user_sessions SET revoked_at = now() WHERE revoked_at IS NULL"'
```

## Restaurar en un servidor nuevo

1. Instala Docker, copia el repositorio y crea el `.env` con secretos **nuevos** (ver [despliegue-y-migracion.md](despliegue-y-migracion.md)). `POSTGRES_USER` y `POSTGRES_DB` pueden ser distintos a los del servidor de origen.
2. Arranca solo la base:

   ```bash
   docker compose -f compose.yaml -f compose.prod.yaml up -d db
   docker compose -f compose.yaml -f compose.prod.yaml ps db     # "healthy"
   ```

3. Copia el respaldo de forma segura (por ejemplo `scp backups/unihub_….dump servidor:/srv/unihub/backups/`).
4. Restaura sobre la base principal (que en este punto está vacía):

   ```bash
   scripts/db/restore.sh backups/unihub_20261001-224751.dump unihub --yes
   ```

5. Arranca la API; el entrypoint aplicará las migraciones que falten:

   ```bash
   docker compose -f compose.yaml -f compose.prod.yaml up -d --build api
   docker compose -f compose.yaml -f compose.prod.yaml exec api flask db current
   ```

6. Comprueba los datos:

   ```bash
   docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT (SELECT count(*) FROM universities) u, (SELECT count(*) FROM users) usuarios, (SELECT count(*) FROM students) estudiantes"'
   ```

Las contraseñas de los usuarios están en la base (hash scrypt): siguen funcionando en el servidor nuevo. `SECRET_KEY` puede ser distinta, porque las sesiones no dependen de ella.

## Programar respaldos

Ejemplo con `cron` en el servidor (todos los días a las 02:30, conservando 14 días):

```bash
crontab -e
```

```
30 2 * * * cd /srv/unihub && scripts/db/backup.sh >> /var/log/unihub-backup.log 2>&1 && find /srv/unihub/backups -name 'unihub_*.dump' -mtime +14 -delete
```

## Retención recomendada

- **Diarios**: conserva los últimos 7 a 14.
- **Semanales**: uno por semana durante 2 meses.
- **Mensuales**: uno por mes durante al menos un año (o lo que exija la política de datos de la institución).
- **Antes de cada despliegue o migración**: un respaldo manual, que se conserva hasta confirmar que todo funciona.
- **Fuera del servidor**: copia los respaldos a otro lugar (almacenamiento de objetos, otro servidor) y cífralos en reposo. Un respaldo que vive en el mismo disco que la base no protege contra la pérdida del servidor.
- **Prueba la restauración** al menos una vez al mes con el procedimiento de base temporal de arriba. Un respaldo que nunca se ha restaurado no es un respaldo.

## Verificación realizada

El 2026-10-01 se ejecutó el procedimiento sobre la base de desarrollo:

1. `scripts/db/backup.sh` → `backups/unihub_20261001-224751.dump` (3,7 MB, 22 tablas con datos).
2. `scripts/db/restore.sh … unihub_restore_check` sin `--create` → falla con "La base unihub_restore_check no existe" (correcto).
3. Con `--create` → restauración completa, migración `0001`. Una segunda restauración sobre la misma base (con `--clean`) también terminó bien.
4. Comparación base original vs. restaurada: 500 estudiantes, 4.629 inscripciones, 68.079 registros de asistencia, 1.897 pagos, 561 usuarios, 108 restricciones y 85 índices en ambas.
5. Un archivo que no es respaldo → rechazado antes de tocar la base. Restaurar sobre `unihub` con confirmación incorrecta → cancelado.
6. `DROP DATABASE unihub_restore_check`.

## Archivos subidos (actividades y entregas)

La base guarda solo la referencia de cada archivo; los bytes están en `UPLOAD_ROOT` (por defecto `backend/instance/uploads`). Un respaldo completo son **las dos cosas**, tomadas en el mismo momento:

```bash
scripts/db/backup.sh
tar -czf backups/uploads_$(date +%Y%m%d-%H%M%S).tgz -C backend/instance uploads
```

En producción los archivos están en el volumen `uploads` (`/data/uploads` dentro del contenedor):

```bash
docker compose -f compose.yaml -f compose.prod.yaml exec -T api tar -czf - -C /data uploads > backups/uploads_$(date +%Y%m%d-%H%M%S).tgz
```

Para restaurar, restaura la base y descomprime la carpeta en la misma ruta (o en el `UPLOAD_ROOT` del servidor nuevo). Si restauras solo la base, las descargas de archivos faltantes responden «El archivo ya no está disponible».
