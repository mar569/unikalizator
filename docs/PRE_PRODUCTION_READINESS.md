# Pre-Production Readiness Report

Дата: 2025-12-30  
База кода: Reels Unique Studio (Python/aiogram/FFmpeg/Celery/Docker)

## Сводка

| Область | Статус |
|---------|--------|
| Профили Soft/Medium/Strong + UX | FIXED (код) / NOT TESTED (Telegram E2E) |
| FFmpeg pipeline | PASS (unit + audit script ранее) |
| Видео без аудио | FIXED + PASS (synthetic test) |
| Повторная отправка без рендера | FIXED (код) / NOT TESTED (Bot API) |
| Docker prod compose | NOT TESTED (нет Docker на dev-машине) |
| VPS deploy | VPS REQUIRED |
| Alembic `20251230_0002` | NOT TESTED на реальной БД в этом прогоне |

**Общий вывод (2025-12-30):** после фиксов polling, `ClientTimeout`, Local Bot API, redis-py 6.x — **READY WITH LIMITATIONS** до полного E2E на VPS (тяжёлый MP4 + Celery render).

**Критические фиксы в релизе:**
- `redis>=6.1` для Celery;
- Local Bot API + `TELEGRAM_LOCAL` для файлов >20 MB;
- фоновая загрузка видео (не блокирует polling);
- `drop_pending_updates` + `telegram-diag`;
- исправлен timeout в `create_bot()` (секунды, не `ClientTimeout`).

## Матрица приёмки (кратко)

| # | Критерий | Статус | Комментарий |
|---|----------|--------|-------------|
| 1 | Архитектура не переписана | PASS | Добавлены профили поверх существующего стека |
| 2 | Telegram flow профили | FIXED | `upload.py` + FSM `choose_profile` |
| 3 | Варианты 1–5, default 2 | FIXED | `DEFAULT_VARIANTS_COUNT`, confirm с изменением |
| 4 | Ровно N результатов | PASS | `variation_service` + pipeline |
| 5 | Последовательный FFmpeg | PASS | `MAX_CONCURRENT_RENDERS=1` |
| 6 | Частичный отказ | PASS | `PARTIALLY_COMPLETED` |
| 7 | Аудио / без аудио | FIXED/PASS | `-an` при отсутствии потока |
| 8 | Re-send | FIXED | `hist:resend:` + `notify_service.resend_variant` |
| 9 | Дубли enqueue | FIXED | `find_active_duplicate` + FSM `job_submitting` |
| 10 | Disk check | PASS (код) | `maintenance`/worker — без mock-теста в этом файле |
| 11 | Persistent PG/Redis | PASS (compose) | `docker-compose.prod.yml` volumes |
| 12 | Секреты не в Git | PASS | `.env.example` only |
| 13 | 4 документа | PASS | этот файл + VPS + DEPLOYMENT + OPERATIONS |
| 14 | E2E Telegram | NOT TESTED | нет prod token в CI |
| 15 | Docker build на Ubuntu | VPS REQUIRED | |

## Исправления в рамках Final TZ

- `app/schemas/processing_profile.py`, `processing_profile_service.py` — базовые конфиги профилей.
- `variation_service.py` — различия вариантов для профилей и шаблонов.
- `ProcessingJob.processing_profile` + миграция `20251230_0002`.
- Bot: профиль → сводка (2 варианта) → опционально смена числа → confirm.
- `video_service.run_job` — рендер по профилю без обязательного шаблона.
- `exporter.py` — корректный экспорт без аудиодорожки.
- History: resend, cancel, retry с профилем.

## Тесты (локально)

Запуск: `pytest` (Windows, FFmpeg в PATH).

- Unit: шаблоны, безопасность, crop, профили, дедуп job.
- Integration FFmpeg: короткий клип с аудио и без аудио.
- `scripts/audit_test_media.py` на `test_media/` — выполнялся в предыдущих итерациях (5 вариантов × 2 файла).

## Риски до production

1. Не проверен полный стек в Docker на Ubuntu 24.04.
2. Не проверен Long Polling + Celery + notify с реальным Telegram.
3. Миграция `processing_profile` должна быть применена на VPS (`alembic upgrade head`).
4. Дублирование задачи при retry сразу после активной задачи на тот же файл — намеренно возвращается существующая активная задача.

## Связанные документы

- [DEPLOYMENT.md](DEPLOYMENT.md)
- [OPERATIONS.md](OPERATIONS.md)
- [VPS_REQUIREMENTS.md](VPS_REQUIREMENTS.md)
- [VIDEO_ENGINE.md](VIDEO_ENGINE.md)