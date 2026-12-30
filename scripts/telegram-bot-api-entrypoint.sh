#!/bin/sh
# Local Bot API (TELEGRAM_LOCAL=1): getFile → absolute path on TELEGRAM_WORK_DIR.
# Official cloud flow (HTTP /file/bot...) does NOT apply — see core.telegram.org/bots/api#getfile
# and tdlib/telegram-bot-api#283, #381. Bot reads the same path via a shared Docker volume.
#
# Default image user is uid 101; our bot runs as uid 1000 (app). Align API server to 1000:1000.
# Pattern: https://github.com/aiogram/telegram-bot-api/issues/30
set -e

APP_UID="${TELEGRAM_STORAGE_UID:-1000}"
APP_GID="${TELEGRAM_STORAGE_GID:-1000}"
WORK_DIR="${TELEGRAM_WORK_DIR:-/var/lib/telegram-bot-api}"
TEMP_DIR="${TELEGRAM_TEMP_DIR:-/tmp/telegram-bot-api}"

if [ "$(id -u)" = "0" ]; then
  echo "telegram-bot-api: storage owner ${APP_UID}:${APP_GID} (shared with bot app user)"

  if id telegram-bot-api >/dev/null 2>&1; then
    deluser telegram-bot-api 2>/dev/null || true
  fi
  if getent group telegram-bot-api >/dev/null 2>&1; then
    delgroup telegram-bot-api 2>/dev/null || true
  fi

  addgroup -g "${APP_GID}" -S telegram-bot-api
  adduser -S -D -H -u "${APP_UID}" -G telegram-bot-api -s /sbin/nologin -h "${WORK_DIR}" telegram-bot-api

  mkdir -p "${WORK_DIR}" "${TEMP_DIR}"
  chown -R telegram-bot-api:telegram-bot-api "${WORK_DIR}" "${TEMP_DIR}"
  # Ensure dirs are traversable if umask ever leaves group-only access
  find "${WORK_DIR}" -type d -exec chmod u+rwx,go+rx {} + 2>/dev/null || true
fi

exec /docker-entrypoint.sh "$@"