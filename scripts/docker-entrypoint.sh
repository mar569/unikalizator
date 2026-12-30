#!/bin/sh
set -e

if [ "$(id -u)" = "0" ]; then
  chown -R app:app /app/storage /app/fonts /app/assets 2>/dev/null || true
  exec gosu app "$0" "$@"
fi

case "$1" in
  migrate)
    exec python -m app.core.migrate
    ;;
  check)
    exec python -m app.main check
    ;;
  telegram-diag)
    exec python -m app.main telegram-diag
    ;;
  bot)
    exec python -m app.main bot
    ;;
  worker)
    exec celery -A app.tasks.celery_app:celery_app worker --loglevel="${CELERY_LOG_LEVEL:-INFO}"
    ;;
  cleanup)
    exec python -c "from app.services.maintenance import cleanup_temp_files; print('removed', cleanup_temp_files())"
    ;;
  *)
    exec "$@"
    ;;
esac