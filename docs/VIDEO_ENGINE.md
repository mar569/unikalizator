# Video Processing Engine — аудит возможностей

Легенда: **FFmpeg** — в пайплайне; **UI** — Telegram Advanced Editor; **Тест** — реальный рендер (test_media / pytest).

| Параметр | FFmpeg | UI | Примечание |
|----------|--------|-----|------------|
| Crop X/Y | да | да (+/-) | `crop` после scale |
| Scale / zoom | да | да | crop+scale в цепочке |
| Aspect 9:16 | да | да | основной формат |
| Rotation | да | частично | в crop filter |
| Speed | да | да (+/-) | setpts + atempo |
| Trim start/end | да | через шаблон JSON | в UI нет кнопок |
| Video fade in (intro) | да | да | `fade=t=in` |
| Video fade out (outro) | да | да | `fade=t=out` |
| Brightness/contrast/sat/gamma | да | частично | eq filter |
| Hue | да | да (+/-) | hue filter |
| Temperature | да | пресеты | colorbalance |
| Sharpness | да | вариант 4 | unsharp |
| Blur | да | да (+/-) | boxblur |
| Color presets | да | да | warm/cool/cinematic/vibrant |
| Audio volume | да | да | volume |
| Audio fade in/out | да | частично | afade |
| Mute | да | да | -an |
| Extra audio track | частично | нет | схема есть, mix неполный |
| Drawtext title/subtitle | да | да | fontfile обязателен |
| SRT/ASS burn-in | да | загрузка файла | subtitles filter |
| PNG logo/watermark | да | загрузка PNG | filter_complex overlay |
| Frame | да | да | drawbox |
| FPS export | да | да | -r |
| CRF | да | да (+/-) | libx264 |
| Bitrate mode | да | да (6 Mbps) | `-b:v` |
| AAC | да | да | audio_bitrate_kbps |
| H.264 | да | по умолчанию | libx264 |

## Отчёты

После каждой задачи в каталоге job:

- `manifest.json` — конфиги вариантов
- `processing_report.json` — probe, filters, encode, время, **SHA256** (целостность файла)

## Варианты (1–5)

`variation_service.build_variant_configs` — редакционные отличия + защита от идентичных JSON-подписей.

## Ограничения

- Overlay без PNG-пути включается только если файл задан.
- Нет заявлений о совместимости с алгоритмами Instagram/TikTok/YouTube.
- SHA256 не используется как «уникальность для соцсетей».