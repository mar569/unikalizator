#!/usr/bin/env bash
# Backup PostgreSQL + user storage to ./backups on the HOST (survives container removal).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"

STAMP="$(date +%Y%m%d_%H%M%S)"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups/$STAMP}"
mkdir -p "$BACKUP_DIR"

set -a
# shellcheck disable=SC1091
source .env
set +a

PG_USER="${POSTGRES_USER:-reels}"
PG_DB="${POSTGRES_DB:-reels_unique_studio}"

echo "==> PostgreSQL dump -> $BACKUP_DIR/postgres.sql.gz"
docker compose -f "$COMPOSE_FILE" exec -T postgres \
  pg_dump -U "$PG_USER" "$PG_DB" | gzip > "$BACKUP_DIR/postgres.sql.gz"

echo "==> Storage archive"
STORAGE_VOLUME="$(docker volume ls -q | grep -E 'storage_data$' | head -n 1 || true)"
if [[ -z "$STORAGE_VOLUME" ]]; then
  echo "WARN: storage_data volume not found, skipping storage tar" >&2
else
  docker run --rm \
    -v "${STORAGE_VOLUME}:/data:ro" \
    -v "$BACKUP_DIR":/backup \
    alpine:3.20 \
    sh -c "cd /data && tar czf /backup/storage.tar.gz ."
fi

cat > "$BACKUP_DIR/README.txt" <<EOF
Backup created: $STAMP
Restore:
  1) gunzip -c postgres.sql.gz | docker compose -f $COMPOSE_FILE exec -T postgres psql -U $PG_USER $PG_DB
  2) tar xzf storage.tar.gz into storage volume (see DEPLOYMENT.md)
EOF

echo "Backup saved to $BACKUP_DIR"