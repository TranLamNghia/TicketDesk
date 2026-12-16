#!/usr/bin/env bash
set -euo pipefail

# Deploy TicketDesk on the production VM.
# Usage:
#   IMAGE_TAG=sha-xxxxxxx ./scripts/deploy.sh
#   HEALTHCHECK_URL=https://ticketdesk.duckdns.org/healthz/ ./scripts/deploy.sh

APP_DIR="${APP_DIR:-/srv/ticketdesk}"
COMPOSE_FILE="${COMPOSE_FILE:-${APP_DIR}/docker-compose.prod.yml}"
export IMAGE_TAG="${IMAGE_TAG:-latest}"
HEALTHCHECK_URL="${HEALTHCHECK_URL:-http://127.0.0.1:8000/healthz/}"

cd "${APP_DIR}"

echo "==> Pulling image tag: ${IMAGE_TAG}"
docker compose -f "${COMPOSE_FILE}" pull

echo "==> Starting database and redis"
docker compose -f "${COMPOSE_FILE}" up -d db redis

echo "==> Running database migrations"
docker compose -f "${COMPOSE_FILE}" run --rm --no-deps web python manage.py migrate --noinput

echo "==> Collecting static files"
docker compose -f "${COMPOSE_FILE}" run --rm --no-deps web python manage.py collectstatic --noinput

echo "==> Starting services"
docker compose -f "${COMPOSE_FILE}" up -d --remove-orphans

echo "==> Waiting for web service to become healthy..."
sleep 5

echo "==> Checking ${HEALTHCHECK_URL}"
curl -fsS "${HEALTHCHECK_URL}"
echo ""
echo "==> Deploy succeeded (IMAGE_TAG=${IMAGE_TAG})"
