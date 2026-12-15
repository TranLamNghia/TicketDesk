#!/usr/bin/env bash
set -euo pipefail

# Backup PostgreSQL database to /srv/ticketdesk/backup/ and prune backups older than 14 days.

APP_DIR="${APP_DIR:-/srv/ticketdesk}"
COMPOSE_FILE="${COMPOSE_FILE:-${APP_DIR}/docker-compose.prod.yml}"
BACKUP_DIR="${BACKUP_DIR:-${APP_DIR}/backup}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

mkdir -p "${BACKUP_DIR}"
DATE_STR="$(date +%Y-%m-%d)"
BACKUP_FILE="${BACKUP_DIR}/ticketdesk_${DATE_STR}.dump"

# Load POSTGRES_USER and POSTGRES_DB from .env if not already set
if [ -f "${APP_DIR}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${APP_DIR}/.env"
  set +a
fi

echo "==> Backing up database '${POSTGRES_DB}' to ${BACKUP_FILE}"
docker compose -f "${COMPOSE_FILE}" exec -T db \
  pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -Fc > "${BACKUP_FILE}"

echo "==> Removing backups older than ${RETENTION_DAYS} days"
find "${BACKUP_DIR}" -type f -name "ticketdesk_*.dump" -mtime "+${RETENTION_DAYS}" -delete

echo "==> Backup completed: ${BACKUP_FILE}"
