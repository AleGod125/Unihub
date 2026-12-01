#!/bin/sh
# Restaura un respaldo de UniHub (creado con backup.sh) en la base que elijas.
#
# Uso:
#   scripts/db/restore.sh ARCHIVO.dump BASE_DESTINO [--create] [--yes]
#
#   --create  crea BASE_DESTINO si no existe (propietario: POSTGRES_USER)
#   --yes     no pregunta la confirmación (necesaria si BASE_DESTINO es POSTGRES_DB)
#
# Usa pg_restore --clean --if-exists --no-owner --no-privileges dentro de una
# sola transacción: o se restaura todo, o la base queda como estaba.
#
# Ejemplos:
#   scripts/db/restore.sh backups/unihub_20261001-220000.dump unihub_restore_check --create
#   docker compose stop api
#   scripts/db/restore.sh backups/unihub_20261001-220000.dump unihub
#   docker compose start api
set -eu

. "$(dirname -- "$0")/_common.sh"

usage() {
  awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
}

FILE=
TARGET_DB=
CREATE=false
ASSUME_YES=false
for arg in "$@"; do
  case $arg in
    -h | --help) usage; exit 0 ;;
    --create) CREATE=true ;;
    --yes) ASSUME_YES=true ;;
    -*) die "Opción desconocida: $arg" ;;
    *)
      if [ -z "$FILE" ]; then FILE=$arg
      elif [ -z "$TARGET_DB" ]; then TARGET_DB=$arg
      else die "Sobran argumentos: $arg"
      fi
      ;;
  esac
done

[ -n "$FILE" ] && [ -n "$TARGET_DB" ] || { usage; exit 2; }
[ -f "$FILE" ] || die "No existe el archivo $FILE"
valid_identifier "$TARGET_DB" || die "Nombre de base no válido: $TARGET_DB"

load_db_settings
require_db_running

# Lectura previa: el archivo debe ser un respaldo válido antes de tocar nada.
compose exec -T db pg_restore --list <"$FILE" >/dev/null \
  || die "$FILE no es un respaldo válido de pg_dump (formato custom)."

if [ "$TARGET_DB" = "$DB_NAME" ] && [ "$ASSUME_YES" != true ]; then
  info "ATENCIÓN: vas a reemplazar el contenido de la base principal ($DB_NAME)."
  info "Detén antes la API (docker compose stop api) para que no haya conexiones abiertas."
  printf 'Escribe el nombre de la base para continuar: '
  read -r answer
  [ "$answer" = "$TARGET_DB" ] || die "Confirmación incorrecta; no se restauró nada."
fi

if ! database_exists "$TARGET_DB"; then
  if [ "$CREATE" = true ]; then
    info "Creando la base $TARGET_DB..."
    psql_db postgres "CREATE DATABASE \"$TARGET_DB\" OWNER \"$DB_USER\"" >/dev/null
  else
    die "La base $TARGET_DB no existe. Créala o usa --create."
  fi
fi

info "Restaurando $FILE en $TARGET_DB..."
compose exec -T db pg_restore -U "$DB_USER" -d "$TARGET_DB" \
  --clean --if-exists --no-owner --no-privileges --single-transaction <"$FILE" \
  || die "pg_restore falló; la transacción se revirtió y $TARGET_DB quedó como estaba."

REVISION=$(psql_db "$TARGET_DB" "SELECT version_num FROM alembic_version" 2>/dev/null || true)
info "Restauración completa en $TARGET_DB (migración: ${REVISION:-desconocida})."
