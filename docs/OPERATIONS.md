# Reels Unique Studio — эксплуатация

## Аудит test_media (реальный FFmpeg)

```bash
python scripts/audit_test_media.py --trim-seconds 15
# полный ролик: без --trim-seconds (дольше)
```

Результаты: `storage/output/audit_test_media/<имя_файла>/` + `manifest.json` + `audit_report.json`.

## Диагностика

```bash
python -m app.main check
python -m app.main check --skip-ffmpeg --skip-db
docker compose ps
docker compose logs -f bot worker postgres redis
```

## Celery

```bash
celery -A app.tasks.celery_app:celery_app inspect ping
celery -A app.tasks.celery_app:celery_app call reels.health_check
```

## База данных

```bash
alembic upgrade head
alembic current
```

Резервная копия PostgreSQL (Docker):

```bash
docker compose exec postgres pg_dump -U reels reels_unique_studio > backup.sql
```

Восстановление:

```bash
cat backup.sql | docker compose exec -T postgres psql -U reels reels_unique_studio
```

## Хранилище

Каталоги `storage/input`, `storage/output`, `storage/temp`.

Удаление результатов задачи — через бот (история) или:

```bash
rm -rf storage/output/job_<ID>
```

## Типичные ошибки

| Симптом | Причина | Действие |
|--------|---------|----------|
| Два бота «борются» за токен | local + VPS polling | Остановить один экземпляр |
| Worker молчит | Redis/очередь | `docker compose restart redis worker` |
| FFmpeg fail | Нет кодеков в PATH | Проверить `ffmpeg -version` в контейнере |
| Доступ запрещён | ID не в `TELEGRAM_ADMIN_IDS` | Добавить свой Telegram ID в `.env` |

## Обновление на VPS

См. [DEPLOYMENT.md](./DEPLOYMENT.md) — `./scripts/deploy.sh`

## Мониторинг ресурсов

```bash
docker stats
df -h
```