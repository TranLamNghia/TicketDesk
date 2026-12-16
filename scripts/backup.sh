#!/usr/bin/env bash
set -euo pipefail

# Back up the PostgreSQL database and uploaded media to /srv/ticketdesk/backup/,
# then prune backups older than 14 days.
# Usage: ./scripts/backup.sh

APP_DIR="${APP_DIR:-/srv/ticketdesk}"
COMPOSE_FILE="${COMPOSE_FILE:-${APP_DIR}/docker-compose.prod.yml}"
BACKUP_DIR="${BACKUP_DIR:-${APP_DIR}/backup}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

# Dumps contain password hashes and emails: only the owner may read them.
umask 077

mkdir -p "${BACKUP_DIR}"
DATE_STR="$(date +%Y-%m-%d)"
DB_FILE="${BACKUP_DIR}/ticketdesk_${DATE_STR}.dump"
MEDIA_FILE="${BACKUP_DIR}/media_${DATE_STR}.tgz"
trap 'rm -f "${DB_FILE}.tmp" "${MEDIA_FILE}.tmp"' EXIT

# Credentials are read inside the db container (single quotes), so .env is never
# sourced by bash: values such as "Name <a@b.c>" would break the script.
echo "==> Backing up database to ${DB_FILE}"
docker compose -f "${COMPOSE_FILE}" exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "${DB_FILE}.tmp"
# Rename only after pg_dump succeeded, so a .dump file is never half-written.
mv "${DB_FILE}.tmp" "${DB_FILE}"

echo "==> Backing up media to ${MEDIA_FILE}"
tar -czf "${MEDIA_FILE}.tmp" -C "${APP_DIR}" media
mv "${MEDIA_FILE}.tmp" "${MEDIA_FILE}"

echo "==> Removing backups older than ${RETENTION_DAYS} days"
find "${BACKUP_DIR}" -type f \
  \( -name "ticketdesk_*.dump" -o -name "media_*.tgz" -o -name "pre_restore_*.dump" \) \
  -mtime "+${RETENTION_DAYS}" -delete

echo "==> Backup completed: ${DB_FILE}, ${MEDIA_FILE}"
