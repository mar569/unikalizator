# Local Bot API — как принимают большие файлы

Официальная документация Telegram ([Bot API](https://core.telegram.org/bots/api#getfile), раздел про self-hosted server):

- В **local mode** после `getFile` вы получаете **абсолютный путь** к файлу на диске сервера.
- **Не нужно** «скачивать» файл отдельным HTTP-запросом, как в облаке (`https://api.telegram.org/file/bot<token>/<file_path>`).

Maintainers TDLib ([issue #381](https://github.com/tdlib/telegram-bot-api/issues/381), [#742](https://github.com/tdlib/telegram-bot-api/issues/742)):

> In local mode the server **does not serve** those files over `/file/bot...`. You access them **on the filesystem**.

Поэтому ошибка **HTTP 404** при попытке скачать через `TELEGRAM_API_BASE_URL/file/bot...` — **ожидаема**, а не признак «неправильного URL».

## Как это делают на практике

| Подход | Когда используют | У нас |
|--------|------------------|--------|
| **Общий volume + чтение по `file_path`** | Docker/K8s, бот и API на одной машине | **Да** — основной путь |
| **Один uid (1000) на API и бот** | Образ `aiogram/telegram-bot-api` по умолчанию пишет под uid **101** | `scripts/telegram-bot-api-entrypoint.sh` |
| **HTTP /file/bot** | Только **облачный** Bot API (относительный `file_path`) | Нет для local |
| **Nginx раздаёт `/var/lib/telegram-bot-api`** | Нужны публичные URL для браузера/CDN | Не требуется (бот копирует в `storage`) |

## Схема (production compose)

```mermaid
sequenceDiagram
    participant TG as Telegram
    participant API as telegram-bot-api
    participant Vol as volume telegram_bot_api_data
    participant Bot as bot (uid 1000)
    participant Store as /app/storage

    TG->>API: upload video
    API->>Vol: write /var/lib/telegram-bot-api/TOKEN/...
    Bot->>API: getFile(file_id)
    API-->>Bot: file_path absolute
    Bot->>Vol: read-only mount, copy
    Bot->>Store: input MP4 for FFmpeg
```

## Компоненты репозитория

| Файл | Роль |
|------|------|
| `docker-compose.prod.yml` | Volume на `telegram-bot-api` (rw) и `bot` (ro) |
| `scripts/telegram-bot-api-entrypoint.sh` | uid/gid **1000** для файлов на volume |
| `app/services/telegram_download.py` | `getFile` → `shutil.copy2` в `storage` |
| `app/services/local_bot_api_volume.py` | Проверка монтирования и прав |
| `python -m app.main telegram-diag` | getMe + проверка volume |

## Проверка на VPS

```bash
docker compose -f docker-compose.prod.yml up -d --build bot telegram-bot-api
docker compose -f docker-compose.prod.yml exec bot python -m app.main telegram-diag
```

Ожидается: `Local Bot API volume: ok=True`.

После загрузки MP4 в логах бота:

`Local Bot API volume copy /var/lib/telegram-bot-api/... -> /app/storage/input/...`

## Альтернатива без смены uid

Если по политике нельзя менять пользователя API-контейнера: ACL/`chmod` на хосте ([aiogram#30](https://github.com/aiogram/telegram-bot-api/issues/30)) или отдельный Nginx с `root /var/lib/telegram-bot-api` — сложнее и не даёт преимуществ для нашего сценария (один бот в Docker).