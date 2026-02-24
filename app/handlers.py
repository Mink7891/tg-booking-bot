from datetime import date
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from app.keyboards import main_menu
from app import db

router = Router()

def is_admin(tg_id: int, admin_ids: set[int]) -> bool:
    return tg_id in admin_ids

@router.message(CommandStart())
async def start(message: Message, config):
    await message.answer(
        "Меню:",
        reply_markup=main_menu(is_admin=is_admin(message.from_user.id, config.admin_ids))
    )

@router.message(Command("genslots"))
async def genslots(message: Message, config):
    if not is_admin(message.from_user.id, config.admin_ids):
        await message.answer("Нет прав администратора.")
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("Использование: /genslots YYYY-MM-DD")
        return

    try:
        day = date.fromisoformat(parts[1])
    except ValueError:
        await message.answer("Неверная дата. Формат: YYYY-MM-DD")
        return

    added = await db.generate_slots(day)
    await message.answer(f"Слоты на {day} созданы/добавлены: {added}")

@router.message(Command("bookings"))
async def bookings(message: Message, config):
    if not is_admin(message.from_user.id, config.admin_ids):
        await message.answer("Нет прав администратора.")
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("Использование: /bookings YYYY-MM-DD")
        return

    try:
        day = date.fromisoformat(parts[1])
    except ValueError:
        await message.answer("Неверная дата. Формат: YYYY-MM-DD")
        return

    rows = await db.list_bookings(day)
    if not rows:
        await message.answer(f"Записей на {day} нет.")
        return

    text = [f"Записи на {day}:"]
    for r in rows:
        t = r["starts_at"].strftime("%H:%M")
        name = r["full_name"] or f"tg:{r['tg_id']}"
        text.append(f"- {t} — {name}")
    await message.answer("\n".join(text))

@router.callback_query(F.data == "book")
async def book_stub(call: CallbackQuery):
    await call.answer()
    await call.message.answer("Запись клиента добавим в следующем коммите.")

@router.callback_query(F.data == "my")
async def my_stub(call: CallbackQuery):
    await call.answer()
    await call.message.answer("Просмотр записи добавим в следующем коммите.")

@router.callback_query(F.data == "cancel")
async def cancel_stub(call: CallbackQuery):
    await call.answer()
    await call.message.answer("Отмена записи добавим в следующем коммите.")