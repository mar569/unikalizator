# Приём видео до 500 MB в боте

Стандартный **Telegram Bot API** не даёт скачивать файлы **> ~20 MB**.  
Чтобы отправлять боту **до `MAX_VIDEO_SIZE_MB` (500)** и получать тяжёлые результаты, в production используется **Local Bot API Server** (`telegram-bot-api` в `docker-compose.prod.yml`).

## Как устроено (важно)

При **`TELEGRAM_LOCAL=1`** метод `getFile` возвращает **абсолютный путь** на диске API-сервера, например:

`/var/lib/telegram-bot-api/<BOT_TOKEN>/documents/file_1.mp4`

- Сервер **не отдаёт** эти файлы по HTTP (`GET /file/bot<token>/...` → **404**). Это ожидаемое поведение TDLib, не баг бота.
- Бот **копирует** файл с **общего Docker volume** в свой `storage` (`app/services/telegram_download.py`).
- Файлы на volume принадлежат процессу `telegram-bot-api`. Образ по умолчанию пишет под **uid 101**, бот работает как **uid 1000** → `Permission denied`.
- Решение: `scripts/telegram-bot-api-entrypoint.sh` поднимает API-сервер с **uid/gid 1000** (как пользователь `app` в боте) и `chown` volume.

## Шаг 1 — API ID и Hash

1. https://my.telegram.org/apps → **api_id** и **api_hash** в `.env`:

```env
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=abcdef0123456789...
TELEGRAM_API_BASE_URL=http://telegram-bot-api:8081
MAX_VIDEO_SIZE_MB=500
TELEGRAM_MAX_SEND_MB=200
TELEGRAM_HTTP_TIMEOUT_SECONDS=7200
```

## Шаг 2 — деплой

```bash
cd /opt/ops/unikalizator
git pull origin main
docker compose -f docker-compose.prod.yml up -d --build bot telegram-bot-api
```

После смены uid перезапустите **telegram-bot-api** (один раз chown на volume в entrypoint).

Проверка:

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml exec bot python -m app.main telegram-diag
```

## Шаг 3 — использование

1. `/start` → «Создать видео» → MP4 (в т.ч. ~135 MB).
2. В логах бота: `Local Bot API volume copy /var/lib/telegram-bot-api/... -> /app/storage/...`
3. Профиль Soft/Medium/Strong → рендер → результаты в чат.

## Без Local Bot API

Не задавайте `TELEGRAM_API_ID`/`HASH` и не поднимайте `telegram-bot-api` — лимит снова **~20 MB**.