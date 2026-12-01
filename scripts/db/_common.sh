#!/bin/sh
# Funciones compartidas por backup.sh y restore.sh. No se ejecuta sola.
#
# Lee POSTGRES_USER y POSTGRES_DB de .env (nunca la contraseña, nunca imprime
# valores secretos). Las variables de entorno del mismo nombre tienen prioridad.
# Todas las operaciones corren dentro del contenedor del servicio "db", así que
# la versión de pg_dump/pg_restore siempre coincide con la del servidor.

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
ENV_FILE=${ENV_FILE:-"$ROOT_DIR/.env"}

die() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

info() {
  printf '%s\n' "$*"
}

# env_value CLAVE VALOR_POR_DEFECTO
# Devuelve el último valor de CLAVE en .env, sin comillas ni comentarios finales.
env_value() {
  _key=$1
  _default=$2
  _val=
  if [ -f "$ENV_FILE" ]; then
    _val=$(sed -n "s/^[[:space:]]*$_key[[:space:]]*=[[:space:]]*//p" "$ENV_FILE" \
      | tail -n 1 \
      | tr -d '\r' \
      | sed -e 's/[[:space:]]#.*$//' -e 's/[[:space:]]*$//' \
            -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/")
  fi
  if [ -n "$_val" ]; then printf '%s' "$_val"; else printf '%s' "$_default"; fi
}

# Solo letras, números y guion bajo: evita inyección en los comandos SQL.
valid_identifier() {
  case $1 in
    '' | *[!A-Za-z0-9_]*) return 1 ;;
    *) return 0 ;;
  esac
}

load_db_settings() {
  DB_USER=${POSTGRES_USER:-$(env_value POSTGRES_USER unihub)}
  DB_NAME=${POSTGRES_DB:-$(env_value POSTGRES_DB unihub)}
  valid_identifier "$DB_USER" || die "POSTGRES_USER no es un identificador válido."
  valid_identifier "$DB_NAME" || die "POSTGRES_DB no es un identificador válido."
}

# Ejecuta docker compose desde la raíz del repositorio (respeta COMPOSE_FILE).
compose() {
  (cd "$ROOT_DIR" && docker compose "$@")
}

require_db_running() {
  command -v docker >/dev/null 2>&1 || die "Docker no está instalado o no está en el PATH."
  if ! compose ps --status running --services 2>/dev/null | grep -qx db; then
    die "El servicio db no está en ejecución. Inícialo con: docker compose up -d db"
  fi
}

# psql_db BASE SQL → ejecuta SQL en BASE y devuelve el resultado sin formato.
psql_db() {
  compose exec -T db psql -U "$DB_USER" -d "$1" -v ON_ERROR_STOP=1 -At -c "$2"
}

database_exists() {
  [ "$(psql_db postgres "SELECT 1 FROM pg_database WHERE datname = '$1'")" = "1" ]
}
