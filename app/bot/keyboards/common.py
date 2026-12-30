from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎬 Создать видео", callback_data="menu:create")],
            [InlineKeyboardButton(text="🧩 Мои шаблоны", callback_data="menu:templates")],
            [InlineKeyboardButton(text="➕ Создать шаблон", callback_data="menu:create_template")],
            [InlineKeyboardButton(text="📂 История обработок", callback_data="menu:history")],
            [InlineKeyboardButton(text="⚙️ Настройки", callback_data="menu:settings")],
            [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="menu:help")],
        ]
    )


def back_to_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="◀️ Главное меню", callback_data="menu:main")]]
    )


def processing_strength_kb() -> InlineKeyboardMarkup:
    """Сила стандартной уникализации (не отдельный режим)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🌤 Мягкая", callback_data="profile:soft")],
            [InlineKeyboardButton(text="⚖️ Стандарт", callback_data="profile:medium")],
            [InlineKeyboardButton(text="🔥 Сильная", callback_data="profile:strong")],
            [InlineKeyboardButton(text="🧩 Свой шаблон (Advanced)", callback_data="profile:custom")],
            [InlineKeyboardButton(text="◀️ Назад к сводке", callback_data="job:back_confirm")],
        ]
    )


def variants_kb() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="1 ✓ по умолч.", callback_data="variants:1"),
            InlineKeyboardButton(text="2", callback_data="variants:2"),
            InlineKeyboardButton(text="3", callback_data="variants:3"),
        ],
        [
            InlineKeyboardButton(text="4", callback_data="variants:4"),
            InlineKeyboardButton(text="5", callback_data="variants:5"),
        ],
        [InlineKeyboardButton(text="◀️ Отмена", callback_data="menu:main")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_job_kb(*, show_change_variants: bool = True) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="✅ Уникализировать", callback_data="job:confirm")],
        [InlineKeyboardButton(text="🎚 Сила обработки", callback_data="job:strength")],
    ]
    if show_change_variants:
        rows.append(
            [InlineKeyboardButton(text="🔢 Количество файлов", callback_data="job:variants")]
        )
    rows.append([InlineKeyboardButton(text="◀️ Отмена", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)