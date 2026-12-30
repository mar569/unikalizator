#!/usr/bin/env bash
# Idempotent production deploy on VPS (does NOT run docker compose down -v).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"

if [[ ! -f .env ]]; then
  echo "ERROR: .env not found. Copy .env.example and configure secrets." >&2
  exit 1
fi

echo "==> Pull latest code"
if ! git pull --ff-only; then
  echo "ERROR: git pull failed. If VPS changed tracked files, run:" >&2
  echo "  git checkout -- scripts/docker-entrypoint.sh && git pull --ff-only" >&2
  exit 1
fi

echo "==> Build images"
docker compose -f "$COMPOSE_FILE" build

echo "==> Run migrations (single lock)"
docker compose -f "$COMPOSE_FILE" run --rm migrate

echo "==> Start / update services"
docker compose -f "$COMPOSE_FILE" up -d

echo "==> Health check"
"$ROOT/scripts/healthcheck.sh"

echo "Deploy finished."