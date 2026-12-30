from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def templates_list_kb(templates: list) -> InlineKeyboardMarkup:
    rows = []
    for template in templates:
        mark = "⭐ " if template.is_default else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{mark}{template.name}",
                    callback_data=f"tpl:open:{template.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="➕ Создать шаблон", callback_data="menu:create_template")])
    rows.append([InlineKeyboardButton(text="◀️ Назад", callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def template_actions_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Редактор", callback_data=f"tpl:edit:{template_id}")],
            [InlineKeyboardButton(text="📋 Применить", callback_data=f"tpl:apply:{template_id}")],
            [
                InlineKeyboardButton(text="📑 Дублировать", callback_data=f"tpl:dup:{template_id}"),
                InlineKeyboardButton(text="⭐ По умолчанию", callback_data=f"tpl:default:{template_id}"),
            ],
            [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"tpl:del:{template_id}")],
            [InlineKeyboardButton(text="◀️ Список", callback_data="menu:templates")],
        ]
    )


def delete_confirm_kb(template_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"tpl:del_yes:{template_id}"),
                InlineKeyboardButton(text="Отмена", callback_data=f"tpl:open:{template_id}"),
            ]
        ]
    )