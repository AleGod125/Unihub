#!/bin/sh
# Copia de seguridad de la base de datos de UniHub (formato custom de pg_dump).
#
# Uso:
#   scripts/db/backup.sh            # respalda POSTGRES_DB (de .env)
#   scripts/db/backup.sh otra_base  # respalda otra base del mismo servidor
#
# Variables opcionales:
#   BACKUP_DIR  carpeta de destino (por defecto: backups/ en la raíz, ignorada por git)
#   ENV_FILE    ruta del .env (por defecto: .env en la raíz)
#
# Resultado: backups/<base>_<AAAAMMDD-HHMMSS>.dump, verificado con pg_restore --list.
set -eu

. "$(dirname -- "$0")/_common.sh"

case ${1:-} in
  -h | --help)
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
    exit 0
    ;;
esac

load_db_settings
TARGET_DB=${1:-$DB_NAME}
valid_identifier "$TARGET_DB" || die "Nombre de base no válido: $TARGET_DB"

BACKUP_DIR=${BACKUP_DIR:-"$ROOT_DIR/backups"}
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR" 2>/dev/null || true

require_db_running
database_exists "$TARGET_DB" || die "La base $TARGET_DB no existe en el servidor."

STAMP=$(date +%Y%m%d-%H%M%S)
FILE="$BACKUP_DIR/${TARGET_DB}_${STAMP}.dump"
PARTIAL="$FILE.partial"

# Un respaldo a medias nunca debe parecer válido: se escribe en .partial y se
# renombra solo si pg_dump y la verificación terminan bien.
trap 'rm -f "$PARTIAL"' EXIT INT TERM
umask 077

info "Respaldando la base $TARGET_DB..."
compose exec -T db pg_dump -U "$DB_USER" -d "$TARGET_DB" --format=custom --compress=6 >"$PARTIAL" \
  || die "pg_dump falló; no se creó ningún respaldo."

[ -s "$PARTIAL" ] || die "El respaldo quedó vacío."

# Verificación: pg_restore debe poder leer el índice del archivo.
ENTRIES=$(compose exec -T db pg_restore --list <"$PARTIAL" | grep -c ' TABLE DATA ' || true)
[ "${ENTRIES:-0}" -gt 0 ] || die "El archivo no contiene datos de tablas; revisa el respaldo."

mv "$PARTIAL" "$FILE"
trap - EXIT INT TERM

SIZE=$(du -h "$FILE" | cut -f1)
info "Respaldo listo: $FILE ($SIZE, $ENTRIES tablas con datos)"
