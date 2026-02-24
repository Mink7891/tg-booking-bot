from datetime import date
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery

from app import db
from app.keyboards import main_menu, days_kb, slots_kb, back_menu_kb

router = Router()

def is_admin(tg_id: int, admin_ids: set[int]) -> bool:
    return tg_id in admin_ids

@router.message(CommandStart())
async def start(message: Message, config):
    await message.answer(
        "Меню:",
        reply_markup=main_menu(is_admin=is_admin(message.from_user.id, config.admin_ids))
    )

# ---------- Admin commands ----------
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

# ---------- Client flow ----------
@router.callback_query(F.data == "book")
async def book(call: CallbackQuery):
    await call.answer()
    await call.message.answer("Выберите дату:", reply_markup=days_kb())

@router.callback_query(F.data.startswith("day:"))
async def choose_day(call: CallbackQuery):
    await call.answer()
    day_str = call.data.split(":", 1)[1]
    day = date.fromisoformat(day_str)

    slots = await db.list_free_slots(day)
    if not slots:
        await call.message.answer(f"Свободных слотов на {day_str} нет.", reply_markup=back_menu_kb())
        return

    await call.message.answer(f"Свободные слоты на {day_str}:", reply_markup=slots_kb(slots))

@router.callback_query(F.data.startswith("slot:"))
async def choose_slot(call: CallbackQuery):
    await call.answer()
    slot_id = int(call.data.split(":", 1)[1])

    res = await db.create_booking(
        tg_id=call.from_user.id,
        full_name=call.from_user.full_name,
        slot_id=slot_id
    )

    if res == "ok":
        await call.message.answer("✅ Вы успешно записаны!", reply_markup=back_menu_kb())
    elif res == "user_has_booking":
        await call.message.answer("У вас уже есть активная запись. Сначала отмените её.", reply_markup=back_menu_kb())
    elif res == "slot_taken":
        await call.message.answer("Этот слот уже заняли. Выберите другой.", reply_markup=back_menu_kb())
    elif res == "slot_closed":
        await call.message.answer("Этот слот закрыт.", reply_markup=back_menu_kb())
    else:
        await call.message.answer("Слот не найден.", reply_markup=back_menu_kb())

@router.callback_query(F.data == "my")
async def my_booking(call: CallbackQuery):
    await call.answer()
    row = await db.get_active_booking_by_tg(call.from_user.id)
    if not row:
        await call.message.answer("Активной записи нет.", reply_markup=back_menu_kb())
        return
    starts = row["starts_at"].strftime("%Y-%m-%d %H:%M")
    await call.message.answer(f"Ваша запись: {starts}", reply_markup=back_menu_kb())

@router.callback_query(F.data == "cancel")
async def cancel_booking(call: CallbackQuery):
    await call.answer()
    ok = await db.cancel_active_booking(call.from_user.id)
    if ok:
        await call.message.answer("❌ Запись отменена.", reply_markup=back_menu_kb())
    else:
        await call.message.answer("Активной записи нет.", reply_markup=back_menu_kb())

@router.callback_query(F.data == "back:menu")
async def back_menu(call: CallbackQuery, config):
    await call.answer()
    await call.message.answer(
        "Меню:",
        reply_markup=main_menu(is_admin=is_admin(call.from_user.id, config.admin_ids))
    )

@router.callback_query(F.data.in_({"help_genslots", "help_bookings"}))
async def admin_help(call: CallbackQuery):
    await call.answer()
    await call.message.answer(
        "Админ-команды:\n"
        "/genslots YYYY-MM-DD — создать слоты\n"
        "/bookings YYYY-MM-DD — посмотреть записи",
        reply_markup=back_menu_kb()
    )