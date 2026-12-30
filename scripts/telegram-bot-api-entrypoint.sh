#!/bin/sh
# Align Local Bot API storage with app user (uid 1000) so the bot can read uploaded files.
# See https://github.com/aiogram/telegram-bot-api/issues/30
# TELEGRAM_LOCAL mode does not serve /file/bot... over HTTP — files are read from disk.
set -e

APP_UID=1000
APP_GID=1000
WORK_DIR=/var/lib/telegram-bot-api

if [ "$(id -u)" = "0" ]; then
  echo "telegram-bot-api: aligning service user to ${APP_UID}:${APP_GID} for shared volume"

  if id telegram-bot-api >/dev/null 2>&1; then
    deluser telegram-bot-api 2>/dev/null || true
  fi
  if getent group "${APP_GID}" >/dev/null 2>&1; then
    EXISTING=$(getent group "${APP_GID}" | cut -d: -f1)
    if [ "$EXISTING" != "telegram-bot-api" ]; then
      groupmod -g 1001 "${EXISTING}" 2>/dev/null || true
    fi
  fi
  addgroup -g "${APP_GID}" telegram-bot-api 2>/dev/null || groupmod -g "${APP_GID}" telegram-bot-api
  adduser -u "${APP_UID}" -G telegram-bot-api -s /sbin/nologin -D -h "${WORK_DIR}" telegram-bot-api 2>/dev/null \
    || usermod -u "${APP_UID}" -G telegram-bot-api telegram-bot-api

  mkdir -p "${WORK_DIR}" /tmp/telegram-bot-api
  chown -R telegram-bot-api:telegram-bot-api "${WORK_DIR}" /tmp/telegram-bot-api
fi

exec /docker-entrypoint.sh "$@"