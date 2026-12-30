from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

SECTIONS = (
    ("video", "🎞 Video"),
    ("color", "🎨 Color"),
    ("audio", "🔊 Audio"),
    ("text", "📝 Text"),
    ("graphics", "🖼 Graphics"),
    ("export", "📤 Export"),
)


def editor_sections_kb(template_id: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"ed:sec:{template_id}:{key}")]
        for key, label in SECTIONS
    ]
    rows.append([InlineKeyboardButton(text="💾 Сохранить", callback_data=f"ed:save:{template_id}")])
    rows.append([InlineKeyboardButton(text="◀️ Шаблон", callback_data=f"tpl:open:{template_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def editor_video_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Соотношение 9:16", callback_data=f"ed:v:ar:{template_id}:9:16"),
                InlineKeyboardButton(text="4:5", callback_data=f"ed:v:ar:{template_id}:4:5"),
            ],
            [
                InlineKeyboardButton(text="crop_x -", callback_data=f"ed:v:cxm:{template_id}"),
                InlineKeyboardButton(text="crop_x +", callback_data=f"ed:v:cxp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="crop_y -", callback_data=f"ed:v:cym:{template_id}"),
                InlineKeyboardButton(text="crop_y +", callback_data=f"ed:v:cyp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="speed -", callback_data=f"ed:v:spm:{template_id}"),
                InlineKeyboardButton(text="speed +", callback_data=f"ed:v:spp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="scale -", callback_data=f"ed:v:scm:{template_id}"),
                InlineKeyboardButton(text="scale +", callback_data=f"ed:v:scp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="intro вкл/выкл", callback_data=f"ed:v:intro:{template_id}"),
                InlineKeyboardButton(text="outro вкл/выкл", callback_data=f"ed:v:outro:{template_id}"),
            ],
            [InlineKeyboardButton(text="◀️ Разделы", callback_data=f"tpl:edit:{template_id}")],
        ]
    )


def editor_color_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="brightness -", callback_data=f"ed:c:brm:{template_id}"),
                InlineKeyboardButton(text="brightness +", callback_data=f"ed:c:brp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="contrast -", callback_data=f"ed:c:ctm:{template_id}"),
                InlineKeyboardButton(text="contrast +", callback_data=f"ed:c:ctp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="saturation -", callback_data=f"ed:c:stm:{template_id}"),
                InlineKeyboardButton(text="saturation +", callback_data=f"ed:c:stp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="preset warm", callback_data=f"ed:c:pr:{template_id}:warm"),
                InlineKeyboardButton(text="cool", callback_data=f"ed:c:pr:{template_id}:cool"),
            ],
            [
                InlineKeyboardButton(text="cinematic", callback_data=f"ed:c:pr:{template_id}:cinematic"),
                InlineKeyboardButton(text="vibrant", callback_data=f"ed:c:pr:{template_id}:vibrant"),
            ],
            [
                InlineKeyboardButton(text="gamma -", callback_data=f"ed:c:gam:{template_id}"),
                InlineKeyboardButton(text="gamma +", callback_data=f"ed:c:gap:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="hue -", callback_data=f"ed:c:hum:{template_id}"),
                InlineKeyboardButton(text="hue +", callback_data=f"ed:c:hup:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="blur -", callback_data=f"ed:c:blm:{template_id}"),
                InlineKeyboardButton(text="blur +", callback_data=f"ed:c:blp:{template_id}"),
            ],
            [InlineKeyboardButton(text="◀️ Разделы", callback_data=f"tpl:edit:{template_id}")],
        ]
    )


def editor_text_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Заголовок: изменить текст", callback_data=f"ed:t:title:{template_id}")],
            [InlineKeyboardButton(text="Заголовок вкл/выкл", callback_data=f"ed:t:toggle:{template_id}")],
            [InlineKeyboardButton(text="Субтитры SRT вкл/выкл", callback_data=f"ed:t:cap:{template_id}")],
            [InlineKeyboardButton(text="Загрузить SRT/ASS", callback_data=f"ed:t:srt:{template_id}")],
            [InlineKeyboardButton(text="◀️ Разделы", callback_data=f"tpl:edit:{template_id}")],
        ]
    )


def editor_audio_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="vol -", callback_data=f"ed:a:vlm:{template_id}"),
                InlineKeyboardButton(text="vol +", callback_data=f"ed:a:vlp:{template_id}"),
            ],
            [InlineKeyboardButton(text="mute вкл/выкл", callback_data=f"ed:a:mute:{template_id}")],
            [
                InlineKeyboardButton(text="fade in +", callback_data=f"ed:a:fin:{template_id}"),
                InlineKeyboardButton(text="fade out +", callback_data=f"ed:a:fout:{template_id}"),
            ],
            [InlineKeyboardButton(text="◀️ Разделы", callback_data=f"tpl:edit:{template_id}")],
        ]
    )


def editor_graphics_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Рамка вкл/выкл", callback_data=f"ed:g:frame:{template_id}")],
            [InlineKeyboardButton(text="Логотип вкл/выкл", callback_data=f"ed:g:logo:{template_id}")],
            [InlineKeyboardButton(text="Путь к логотипу (PNG)", callback_data=f"ed:g:logopath:{template_id}")],
            [InlineKeyboardButton(text="Водяной знак вкл/выкл", callback_data=f"ed:g:wm:{template_id}")],
            [InlineKeyboardButton(text="◀️ Разделы", callback_data=f"tpl:edit:{template_id}")],
        ]
    )


def editor_export_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="CRF -", callback_data=f"ed:e:crfm:{template_id}"),
                InlineKeyboardButton(text="CRF +", callback_data=f"ed:e:crfp:{template_id}"),
            ],
            [
                InlineKeyboardButton(text="FPS 24", callback_data=f"ed:e:fps:{template_id}:24"),
                InlineKeyboardButton(text="30", callback_data=f"ed:e:fps:{template_id}:30"),
            ],
            [
                InlineKeyboardButton(text="CRF режим", callback_data=f"ed:e:crfmode:{template_id}"),
                InlineKeyboardButton(text="Bitrate 6M", callback_data=f"ed:e:br:{template_id}:6000"),
            ],
            [InlineKeyboardButton(text="◀️ Разделы", callback_data=f"tpl:edit:{template_id}")],
        ]
    )