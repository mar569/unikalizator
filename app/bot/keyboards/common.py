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


def processing_profile_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⚡ Уникализация Pro", callback_data="profile:uniqualize")],
            [InlineKeyboardButton(text="🌤 Soft", callback_data="profile:soft")],
            [InlineKeyboardButton(text="⚖️ Medium", callback_data="profile:medium")],
            [InlineKeyboardButton(text="🔥 Strong", callback_data="profile:strong")],
            [InlineKeyboardButton(text="🧩 Свой шаблон", callback_data="profile:custom")],
            [InlineKeyboardButton(text="◀️ Отмена", callback_data="menu:main")],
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
        [InlineKeyboardButton(text="✅ Запустить обработку", callback_data="job:confirm")],
    ]
    if show_change_variants:
        rows.append(
            [InlineKeyboardButton(text="🔢 Изменить количество", callback_data="job:variants")]
        )
    rows.append([InlineKeyboardButton(text="◀️ Отмена", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)