#!/usr/bin/env bash
set -euo pipefail

# Deploy TicketDesk on the production VM.
# Usage:
#   IMAGE_TAG=sha-xxxxxxx ./scripts/deploy.sh
#   HEALTHCHECK_URL=https://ticketdesk.duckdns.org/healthz/ ./scripts/deploy.sh
#   SKIP_BACKUP=1 ./scripts/deploy.sh   # only when a backup cannot run (disk full)

APP_DIR="${APP_DIR:-/srv/ticketdesk}"
COMPOSE_FILE="${COMPOSE_FILE:-${APP_DIR}/docker-compose.prod.yml}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export IMAGE_TAG="${IMAGE_TAG:-latest}"
HEALTHCHECK_URL="${HEALTHCHECK_URL:-http://127.0.0.1:8000/healthz/}"

cd "${APP_DIR}"

echo "==> Pulling image tag: ${IMAGE_TAG}"
docker compose -f "${COMPOSE_FILE}" pull

echo "==> Starting database and redis"
docker compose -f "${COMPOSE_FILE}" up -d --wait db redis

if [ "${SKIP_BACKUP:-0}" = "1" ]; then
  echo "==> SKIP_BACKUP=1: no backup before migrations"
else
  echo "==> Backing up before migrations"
  "${SCRIPT_DIR}/backup.sh"
fi

echo "==> Running database migrations"
docker compose -f "${COMPOSE_FILE}" run --rm --no-deps web python manage.py migrate --noinput

echo "==> Collecting static files"
docker compose -f "${COMPOSE_FILE}" run --rm --no-deps web python manage.py collectstatic --noinput

echo "==> Starting services"
docker compose -f "${COMPOSE_FILE}" up -d --remove-orphans

echo "==> Waiting for ${HEALTHCHECK_URL}"
curl -fsS --retry 12 --retry-delay 5 --retry-all-errors --max-time 10 \
  "${HEALTHCHECK_URL}"
echo ""
echo "==> Deploy succeeded (IMAGE_TAG=${IMAGE_TAG})"
