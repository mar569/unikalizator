# Уникализация видео (Pro)

Режим **⚡ Уникализация Pro** и профили Soft / Medium / Strong используют быстрый пайплайн FFmpeg:

- микро-сдвиг скорости, кропа, масштаба, поворота;
- цвет (hue, saturation, brightness, contrast, gamma);
- лёгкое зерно (`noise` filter);
- аудио: volume, highpass, `atempo` под скорость;
- новые метаданные (`-map_metadata -1`);
- кодирование **x264 veryfast**, CRF ~23 — ориентир **1–3 мин** на ролик ~2 мин / 100+ MB на типичном VPS (1 vCPU).

По умолчанию **1 вариант** — быстрее отдача в чат; 2–5 вариантов умножают время.

Переменные `.env`:

```env
DEFAULT_VARIANTS_COUNT=1
UNIQUALIZE_FFMPEG_PRESET=veryfast
UNIQUALIZE_CRF=23
UNIQUALIZE_AUDIO_BITRATE_KBPS=160
```

Мониторинг: `docker compose -f docker-compose.prod.yml logs worker -f` — строки `variant N/M rendering`, `render_time_seconds` в отчёте.