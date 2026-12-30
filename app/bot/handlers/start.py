from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards.common import back_to_menu_kb, main_menu_kb
from app.bot.db import run_db
from app.database.repositories import UserRepository

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()

    def register(session):
        UserRepository(session).get_or_create(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
        )

    await run_db(register)
    await message.answer(
        "Reels Unique Studio\n\nВыберите действие:",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data == "menu:main")
async def menu_main(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Главное меню:", reply_markup=main_menu_kb())
    await callback.answer()


@router.callback_query(F.data == "menu:help")
async def menu_help(callback: CallbackQuery) -> None:
    text = (
        "ℹ️ Помощь\n\n"
        "1. Смонтируйте ролик в CapCut и экспортируйте вертикальный MP4.\n"
        "2. «Создать видео» — отправьте файл боту.\n"
        "3. Бот сразу предложит уникализацию (стандарт); при желании — сменить силу или шаблон.\n"
        "4. По умолчанию — 1 готовый файл; можно сделать 2–5 перед запуском.\n"
        "5. В «Истории» — повторная отправка готового файла без рендера.\n\n"
        "⚠️ Файлы до 500 MB — только с Local Bot API на сервере "
        "(TELEGRAM_API_ID/HASH, docs/TELEGRAM_LARGE_FILES.md). "
        "Иначе лимит Telegram ~20 MB.\n\n"
        "Не запускайте бота локально и на VPS с одним BOT_TOKEN одновременно."
    )
    await callback.message.edit_text(text, reply_markup=back_to_menu_kb())
    await callback.answer()


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Действие отменено.", reply_markup=main_menu_kb())