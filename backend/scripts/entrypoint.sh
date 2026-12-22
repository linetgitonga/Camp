#!/usr/bin/env bash
set -euo pipefail
# Wait for Postgres to ACCEPT connections (pg_isready), then start the CMD.
# Never run migrations here; use migrate.sh. TCP-open alone is not enough
# because Postgres accepts sockets while still starting up.
DB_HOST="${DB_HOST:-db}"
DB_USER="${DB_USER:-campaign}"
if command -v pg_isready >/dev/null 2>&1; then
  for i in $(seq 1 60); do
    if pg_isready -h "$DB_HOST" -U "$DB_USER" >/dev/null 2>&1; then
      break
    fi
    echo "waiting for postgres $DB_HOST ($i/60)"
    sleep 2
  done
  pg_isready -h "$DB_HOST" -U "$DB_USER"
else
  for i in $(seq 1 30); do
    if (echo > /dev/tcp/"$DB_HOST"/"${DB_PORT:-5432}") >/dev/null 2>&1; then
      break
    fi
    echo "waiting for db $DB_HOST ($i/30)"
    sleep 2
  done
fi
# Optional: wait until migrations are applied (readyz equivalent for worker/beat).
if [ "${WAIT_FOR_MIGRATIONS:-}" = "1" ]; then
  for i in $(seq 1 60); do
    if python manage.py migrate --check >/dev/null 2>&1; then
      break
    fi
    echo "waiting for migrations ($i/60)"
    sleep 5
  done
fi
exec "$@"
