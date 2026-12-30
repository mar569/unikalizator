# Reels Unique Studio

Telegram-бот для редакционных вариаций коротких видео (1–5 вариантов) с Advanced-шаблонами и FFmpeg.

Спецификация: [SPECIFICATION.md](./SPECIFICATION.md)  
Production (VPS): [DEPLOYMENT.md](./DEPLOYMENT.md)  
Файлы до 500 MB: [docs/TELEGRAM_LARGE_FILES.md](./docs/TELEGRAM_LARGE_FILES.md) · архитектура Local API: [docs/LOCAL_BOT_API_ARCHITECTURE.md](./docs/LOCAL_BOT_API_ARCHITECTURE.md)  
Эксплуатация: [OPERATIONS.md](./OPERATIONS.md)

## Возможности

- Главное меню, FSM, доступ по `TELEGRAM_ADMIN_IDS`
- Загрузка видео с проверкой размера и FFprobe
- Advanced Template Manager (Video / Color / Audio / Text / Graphics / Export)
- До 5 содержательных вариантов + `manifest.json`
- Очередь Redis + Celery, уведомления в Telegram
- История обработок, удаление результатов
- Docker Compose для local и VPS

## Требования

- Python 3.12+
- FFmpeg / FFprobe
- PostgreSQL 16+
- Redis 7+
- Docker (рекомендуется для продакшена)

## Локальный запуск

```powershell
cd d:\PROJECTS\Unik
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Заполните `.env`:

- `BOT_TOKEN` — токен от [@BotFather](https://t.me/BotFather)
- `TELEGRAM_ADMIN_IDS` — ваш числовой Telegram ID (через [@userinfobot](https://t.me/userinfobot))
- `DATABASE_URL` / `REDIS_URL` — при локальном Docker или своих сервисах

Поднимите PostgreSQL и Redis (или `docker compose up -d postgres redis`).

```powershell
alembic upgrade head
python -m app.main check
python -m app.main bot
```

Во втором терминале — worker:

```powershell
celery -A app.tasks.celery_app:celery_app worker --loglevel=INFO
```

Тесты:

```powershell
pytest
```

## Docker Compose (полный стек)

```powershell
copy .env.example .env
# BOT_TOKEN и TELEGRAM_ADMIN_IDS обязательны

docker compose build
docker compose up -d
docker compose logs -f bot worker
```

**Важно:** не запускайте polling локально и на VPS с одним `BOT_TOKEN`.

## VPS (Ubuntu 24.04)

1. Установите Docker и Docker Compose.
2. Клонируйте проект, создайте `.env` из `.env.example`.
3. `docker compose up -d --build`
4. Проверка: `docker compose exec bot python -m app.main check`
5. Логи: `docker compose logs -f bot worker`

Рекомендуемые ресурсы: 4 vCPU, 8 GB RAM, SSD 80+ GB (см. SPECIFICATION.md).

## Структура

```
app/bot/           # Telegram UI
app/services/      # бизнес-логика
app/video_engine/  # FFmpeg
app/database/      # SQLAlchemy + репозитории
app/tasks/         # Celery
migrations/        # Alembic
storage/           # файлы пользователя
tests/
```

## Переменные окружения

См. [.env.example](./.env.example).

## Лицензия

Персональный проект. Соблюдайте авторские права на видео и музыку.