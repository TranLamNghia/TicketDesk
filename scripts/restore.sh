#!/usr/bin/env bash
set -euo pipefail

# Restore the PostgreSQL database from a custom-format (.dump) backup file.
# Usage: ./scripts/restore.sh /srv/ticketdesk/backup/ticketdesk_YYYY-MM-DD_HHMMSS.dump
#
# Media is restored separately (see docs/Runbook.md):
#   tar -xzf /srv/ticketdesk/backup/media_YYYY-MM-DD_HHMMSS.tgz -C /srv/ticketdesk

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 <path-to-backup.dump>" >&2
  exit 1
fi

BACKUP_FILE="$1"
if [ ! -f "${BACKUP_FILE}" ]; then
  echo "Error: Backup file not found: ${BACKUP_FILE}" >&2
  exit 1
fi

APP_DIR="${APP_DIR:-/srv/ticketdesk}"
COMPOSE_FILE="${COMPOSE_FILE:-${APP_DIR}/docker-compose.prod.yml}"
BACKUP_DIR="${BACKUP_DIR:-${APP_DIR}/backup}"
HEALTHCHECK_URL="${HEALTHCHECK_URL:-http://127.0.0.1:8000/healthz/}"
COMPOSE=(docker compose -f "${COMPOSE_FILE}")

umask 077
mkdir -p "${BACKUP_DIR}"

# Safety net: snapshot the current database first, under a name that never
# overwrites the daily backup being restored.
SNAPSHOT="${BACKUP_DIR}/pre_restore_$(date +%Y-%m-%d_%H%M%S).dump"
echo "==> Saving current database to ${SNAPSHOT}"
"${COMPOSE[@]}" exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "${SNAPSHOT}"

# Stop everything that writes to the database. If the restore fails, the trap
# still starts them again. "start" reuses the existing containers, so no
# IMAGE_TAG is needed.
echo "==> Stopping web, worker and beat"
trap 'echo "==> Restore failed, starting web, worker and beat"; "${COMPOSE[@]}" start web worker beat' EXIT
"${COMPOSE[@]}" stop web worker beat

# --single-transaction: any error rolls the whole restore back.
# --no-owner/--no-acl: the dump may come from a database with other roles.
echo "==> Restoring database from ${BACKUP_FILE}"
"${COMPOSE[@]}" exec -T db \
  sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-acl --single-transaction' \
  < "${BACKUP_FILE}"

trap - EXIT
echo "==> Starting web, worker and beat"
"${COMPOSE[@]}" start web worker beat

echo "==> Waiting for ${HEALTHCHECK_URL}"
curl -fsS --retry 12 --retry-delay 5 --retry-all-errors --max-time 10 \
  "${HEALTHCHECK_URL}"
echo ""
echo "==> Restore completed (previous data kept in ${SNAPSHOT})"
