#!/usr/bin/env bash
set -euo pipefail

# Back up the PostgreSQL database and uploaded media to /srv/ticketdesk/backup/,
# then prune backups older than 14 days.
# Usage: ./scripts/backup.sh
# Also called by deploy.sh before migrations, so file names carry the time:
# a second backup on the same day never overwrites the 03:00 one.

APP_DIR="${APP_DIR:-/srv/ticketdesk}"
COMPOSE_FILE="${COMPOSE_FILE:-${APP_DIR}/docker-compose.prod.yml}"
BACKUP_DIR="${BACKUP_DIR:-${APP_DIR}/backup}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
MIN_FREE_MB="${MIN_FREE_MB:-1024}"

# Dumps contain password hashes and emails: only the owner may read them.
umask 077

mkdir -p "${BACKUP_DIR}"

# PostgreSQL shares this disk: a dump that fills it would take the database down
FREE_MB="$(df -Pm "${BACKUP_DIR}" | awk 'NR==2 {print $4}')"
if [ "${FREE_MB}" -lt "${MIN_FREE_MB}" ]; then
  echo "Error: only ${FREE_MB} MB free in ${BACKUP_DIR}, need ${MIN_FREE_MB} MB" >&2
  exit 1
fi

STAMP="$(date +%Y-%m-%d_%H%M%S)"
DB_FILE="${BACKUP_DIR}/ticketdesk_${STAMP}.dump"
MEDIA_FILE="${BACKUP_DIR}/media_${STAMP}.tgz"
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
