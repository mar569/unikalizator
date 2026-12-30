# Приём видео до 500 MB в боте

Стандартный **Telegram Bot API** не даёт скачивать файлы **> ~20 MB**.  
Чтобы отправлять боту **до `MAX_VIDEO_SIZE_MB` (500)** и получать тяжёлые результаты, в production используется **Local Bot API Server** (`telegram-bot-api` в `docker-compose.prod.yml`).

## Шаг 1 — API ID и Hash

1. Откройте https://my.telegram.org/apps (войти под своим номером).
2. Создайте приложение (любое имя).
3. Скопируйте **api_id** и **api_hash** в `.env` на VPS:

```env
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=abcdef0123456789...
TELEGRAM_API_BASE_URL=http://telegram-bot-api:8081
MAX_VIDEO_SIZE_MB=500
TELEGRAM_MAX_SEND_MB=200
TELEGRAM_HTTP_TIMEOUT_SECONDS=7200
```

`TELEGRAM_API_BASE_URL` в Docker prod подставляется из compose; в `.env` можно дублировать для ясности.

## Шаг 2 — деплой

```bash
cd /opt/ops/unikalizator
./scripts/deploy.sh
```

Проверка контейнеров:

```bash
docker compose -f docker-compose.prod.yml ps
# должен быть telegram-bot-api + bot + worker
```

Контейнер `bot` **не** монтирует `telegram_bot_api_data`: файлы на volume принадлежат
процессу `telegram-bot-api` (другой Unix-пользователь). Бот скачивает их **только по HTTP**
на `TELEGRAM_API_BASE_URL` (`app/services/telegram_download.py`). Так устроен Local Bot API
Server по документации Telegram; прямое чтение с диска даёт `Permission denied`.

## Шаг 3 — использование

1. `/start` → «Создать видео» → отправьте MP4 (в т.ч. ~135 MB).
2. Бот скачает через local API, проверит FFprobe, предложит профиль Soft/Medium/Strong.
3. Готовые файлы отправляются в чат (до `TELEGRAM_MAX_SEND_MB`).

## Диск и RAM

- Одна задача 500 MB × (исходник + варианты + temp) — закладывайте **несколько GB** свободного места (`STORAGE_MIN_FREE_GB`).
- Скачивание/отправка больших файлов может занимать **минуты** — это нормально.

## Без Local Bot API

Удалите/не задавайте `TELEGRAM_API_ID`/`HASH` и не поднимайте `telegram-bot-api` — тогда лимит снова **~20 MB** (сжатый экспорт из CapCut).