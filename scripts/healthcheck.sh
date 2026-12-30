#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"

echo "==> Container status"
docker compose -f "$COMPOSE_FILE" ps

echo "==> App check (bot container)"
docker compose -f "$COMPOSE_FILE" exec -T bot python -m app.main check || {
  echo "WARN: in-container check failed (is bot up?)" >&2
}

echo "==> Telegram API (getMe via bot container)"
docker compose -f "$COMPOSE_FILE" exec -T bot python -m app.main telegram-diag || {
  echo "WARN: telegram-diag failed (BOT_TOKEN / local Bot API?)" >&2
}

echo "==> Celery ping"
docker compose -f "$COMPOSE_FILE" exec -T worker celery -A app.tasks.celery_app:celery_app inspect ping || {
  echo "WARN: celery inspect ping failed" >&2
}

echo "==> Disk usage (storage volume)"
docker compose -f "$COMPOSE_FILE" exec -T worker python -c "from app.services.maintenance import check_disk_space; print(check_disk_space())"

echo "Healthcheck script completed."