#!/usr/bin/env bash
set -euo pipefail

# Restore PostgreSQL database from a custom-format (.dump) backup file.
# Usage: ./scripts/restore.sh /srv/ticketdesk/backup/ticketdesk_YYYY-MM-DD.dump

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

if [ -f "${APP_DIR}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${APP_DIR}/.env"
  set +a
fi

echo "==> Restoring database '${POSTGRES_DB}' from ${BACKUP_FILE}"
docker compose -f "${COMPOSE_FILE}" exec -T db \
  pg_restore -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists < "${BACKUP_FILE}"

echo "==> Restore completed"
