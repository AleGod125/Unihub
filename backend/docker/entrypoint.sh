#!/bin/sh
# Waits for PostgreSQL, optionally applies migrations, then runs the command.
set -e

echo "Esperando a PostgreSQL en ${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432}..."
until pg_isready -h "${POSTGRES_HOST:-db}" -p "${POSTGRES_PORT:-5432}" -U "${POSTGRES_USER}" -q; do
  sleep 1
done

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  flask db upgrade
fi

exec "$@"
