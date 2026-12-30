# Развёртывание Reels Unique Studio (VPS + GitHub + Docker)

> Каноническая копия для production-чеклиста: `docs/DEPLOYMENT.md` (дубликат в корне `DEPLOYMENT.md` для обратной совместимости).

Документ для схемы: **разработка в Cursor на Windows** → **Git push на GitHub** → **git pull на VPS** → **Docker Compose production**.

Домен можно подключить позже (для webhook); **сейчас используется только Long Polling** — публичный HTTP для Telegram не нужен.

---

## 1. Архитектура production

| Сервис | Назначение |
|--------|------------|
| **postgres** | БД (volume `postgres_data`, порт наружу не публикуется) |
| **redis** | Брокер Celery + lock polling/migrations |
| **migrate** | Однократный `alembic upgrade head` с Redis-lock |
| **bot** | **Один** процесс Long Polling (Redis-lock) |
| **worker** | Celery FFmpeg-рендер |

Файл стека: `docker-compose.prod.yml`.

Пользовательские файлы: Docker volume `storage_data` (input/output/temp/subs).

---

## 2. Подготовка VPS (Ubuntu 24.04)

Рекомендации (выполняете вы по SSH):

- Пользователь с sudo, вход по SSH-ключу, `PasswordAuthentication no`
- UFW: `allow OpenSSH`, **не открывать** 5432/6379
- `apt update && apt upgrade`
- Установить Docker и Compose plugin: [docs.docker.com](https://docs.docker.com/engine/install/ubuntu/)
- Каталог проекта, например `/opt/reels-unique-studio`
- Права на каталог: пользователь deploy владеет репозиторием
- `.env` только на сервере, `chmod 600 .env`

---

## 3. Подключение GitHub

На VPS:

```bash
cd /opt
git clone https://github.com/<USER>/<REPO>.git reels-unique-studio
cd reels-unique-studio
```

Для приватного репозитория — Deploy Key или PAT (не хранить токены в репозитории).

---

## 4. Создание `.env`

```bash
cp .env.example .env
nano .env
```

Обязательно задайте:

- `BOT_TOKEN` — от @BotFather
- `TELEGRAM_ADMIN_IDS` — ваш числовой ID
- `POSTGRES_PASSWORD` — сильный пароль
- `DATABASE_URL` и compose подставят host `postgres` автоматически в prod

**Не коммитьте `.env` в Git.**

---

## 5. Первый запуск

```bash
chmod +x scripts/*.sh
./scripts/deploy.sh
```

Или вручную:

```bash
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml run --rm migrate
docker compose -f docker-compose.prod.yml up -d
./scripts/healthcheck.sh
```

---

## 6. Проверка Telegram Long Polling

1. **Только один** экземпляр бота: не запускайте `python -m app.main bot` на ПК с тем же токеном.
2. Логи: `docker compose -f docker-compose.prod.yml logs -f bot`
3. В Telegram: `/start` — должно открыться меню (если ваш ID в `TELEGRAM_ADMIN_IDS`).
4. При втором bot-контейнере процесс завершится с ошибкой polling lock.

---

## 7. Проверка Celery Worker

```bash
docker compose -f docker-compose.prod.yml exec worker celery -A app.tasks.celery_app:celery_app inspect ping
docker compose -f docker-compose.prod.yml exec worker celery -A app.tasks.celery_app:celery_app call reels.health_check
```

---

## 8. Обновление после push в GitHub

На VPS:

```bash
cd /opt/reels-unique-studio
./scripts/deploy.sh
```

Скрипт выполняет: `git pull` → `build` → `migrate` → `up -d` → healthcheck.  
**Не использует** `docker compose down -v`.

---

## 9. Backup

```bash
./scripts/backup.sh
```

Результат: `backups/<timestamp>/postgres.sql.gz`, `storage.tar.gz`, `README.txt` на **хосте VPS**.

Расписание (cron на VPS):

```cron
0 3 * * * /opt/reels-unique-studio/scripts/backup.sh >> /var/log/reels-backup.log 2>&1
```

### Восстановление PostgreSQL

```bash
gunzip -c backups/<stamp>/postgres.sql.gz | \
  docker compose -f docker-compose.prod.yml exec -T postgres \
  psql -U reels reels_unique_studio
```

### Восстановление storage

```bash
VOLUME=$(docker volume ls -q | grep storage_data | head -1)
docker run --rm -v "${VOLUME}:/data" -v "$PWD/backups/<stamp>:/backup" alpine:3.20 \
  sh -c "cd /data && tar xzf /backup/storage.tar.gz"
```

---

## 10. Логи и диагностика

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f bot
docker compose -f docker-compose.prod.yml logs -f worker
docker compose -f docker-compose.prod.yml logs --tail=100 postgres
docker compose -f docker-compose.prod.yml exec bot python -m app.main check
docker compose -f docker-compose.prod.yml exec worker python -c "from app.services.maintenance import check_disk_space; print(check_disk_space())"
```

Типичные проблемы — см. [OPERATIONS.md](./OPERATIONS.md).

---

## 11. Перезапуск и остановка

```bash
# Перезапуск одного сервиса
docker compose -f docker-compose.prod.yml restart worker

# Безопасная остановка (данные в volumes сохраняются)
docker compose -f docker-compose.prod.yml stop

# Запуск снова
docker compose -f docker-compose.prod.yml up -d
```

---

## 12. Локальная разработка (Windows)

```powershell
docker compose up -d postgres redis migrate
.\.venv\Scripts\python -m app.main bot   # только если бот НЕ запущен на VPS
celery -A app.tasks.celery_app:celery_app worker --loglevel=INFO
```

Dev-файл: `docker-compose.yml` (порты 5432/6379 для localhost).

---

## 13. Worker и FFmpeg на слабом VPS

В `.env`:

```env
MAX_CONCURRENT_RENDERS=1
CELERY_WORKER_CONCURRENCY=1
FFMPEG_RENDER_TIMEOUT_SECONDS=7200
MAX_VIDEO_SIZE_MB=100
```

---

## 14. Большие файлы в Telegram

По умолчанию `TELEGRAM_MAX_SEND_MB=49`. Более крупные результаты сохраняются в `storage/output`, в чат уходит сообщение с пояснением.

Для увеличения лимита в будущем: [Local Bot API Server](https://core.telegram.org/bots/api#using-a-local-bot-api-server) и `TELEGRAM_API_BASE_URL` (без перехода на webhook).

---

## 15. Переход на webhook (позже)

Бизнес-логика в `app/bot/handlers/` не меняется. Потребуется отдельный entrypoint (HTTP + `Dispatcher.feed_update`), домен и TLS. Long Polling отключается (`BOT_POLLING_ENABLED=false`).

---

## 16. GitHub Actions

- `/.github/workflows/ci.yml` — тесты и `docker compose config` на push
- `deploy-vps.yml.example` — шаблон SSH-деплоя (секреты только в GitHub Settings)

---

## 17. Чеклист после деплоя

- [ ] `docker compose -f docker-compose.prod.yml ps` — все healthy/running
- [ ] `/start` в боте
- [ ] Тестовая обработка 1 варианта
- [ ] `inspect ping` у worker
- [ ] `./scripts/backup.sh` отрабатывает
- [ ] На ПК **не** запущен второй polling с тем же токеном