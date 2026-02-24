from datetime import date
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery

from app import db
from app.keyboards import main_menu, days_kb, admin_days_kb, slots_kb, back_menu_kb

router = Router()


def is_admin(tg_id: int, admin_ids: set[int]) -> bool:
    return tg_id in admin_ids


async def _safe_delete(message):
    try:
        await message.delete()
    except Exception:
        # Сообщение могло уже быть удалено или слишком старое — игнорируем ошибку
        pass


@router.message(CommandStart())
async def start(message: Message, config):
    admin = is_admin(message.from_user.id, config.admin_ids)
    text = "Админ-меню:" if admin else "Клиентское меню:"
    await message.answer(
        text,
        reply_markup=main_menu(is_admin=admin),
    )


# ---------- Admin: через команды (оставляем как альтернативу) ----------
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


# ---------- Admin: через кнопки ----------
@router.callback_query(F.data == "admin:genslots")
async def admin_genslots_start(call: CallbackQuery, config):
    await call.answer()
    if not is_admin(call.from_user.id, config.admin_ids):
        await call.message.answer("Нет прав администратора.")
        return

    await _safe_delete(call.message)
    await call.message.answer(
        "Выберите дату для генерации слотов:",
        reply_markup=admin_days_kb("genslots"),
    )


@router.callback_query(F.data == "admin:bookings")
async def admin_bookings_start(call: CallbackQuery, config):
    await call.answer()
    if not is_admin(call.from_user.id, config.admin_ids):
        await call.message.answer("Нет прав администратора.")
        return

    await _safe_delete(call.message)
    await call.message.answer(
        "Выберите дату для просмотра записей:",
        reply_markup=admin_days_kb("bookings"),
    )


@router.callback_query(F.data.startswith("admin:genslots:"))
async def admin_genslots_day(call: CallbackQuery, config):
    await call.answer()
    if not is_admin(call.from_user.id, config.admin_ids):
        await call.message.answer("Нет прав администратора.")
        return

    _, _, day_str = call.data.split(":", 2)
    day = date.fromisoformat(day_str)

    await _safe_delete(call.message)
    added = await db.generate_slots(day)
    await call.message.answer(f"Слоты на {day} созданы/добавлены: {added}", reply_markup=back_menu_kb())


@router.callback_query(F.data.startswith("admin:bookings:"))
async def admin_bookings_day(call: CallbackQuery, config):
    await call.answer()
    if not is_admin(call.from_user.id, config.admin_ids):
        await call.message.answer("Нет прав администратора.")
        return

    _, _, day_str = call.data.split(":", 2)
    day = date.fromisoformat(day_str)

    rows = await db.list_bookings(day)
    await _safe_delete(call.message)

    if not rows:
        await call.message.answer(f"Записей на {day} нет.", reply_markup=back_menu_kb())
        return

    text = [f"Записи на {day}:"]
    for r in rows:
        t = r["starts_at"].strftime("%H:%M")
        name = r["full_name"] or f"tg:{r['tg_id']}"
        text.append(f"- {t} — {name}")

    await call.message.answer("\n".join(text), reply_markup=back_menu_kb())


# ---------- Client flow ----------
@router.callback_query(F.data == "book")
async def book(call: CallbackQuery):
    await call.answer()
    await _safe_delete(call.message)
    await call.message.answer("Выберите дату:", reply_markup=days_kb())


@router.callback_query(F.data.startswith("day:"))
async def choose_day(call: CallbackQuery):
    await call.answer()
    day_str = call.data.split(":", 1)[1]
    day = date.fromisoformat(day_str)

    slots = await db.list_free_slots(day)
    await _safe_delete(call.message)

    if not slots:
        await call.message.answer(
            f"Свободных слотов на {day_str} нет.",
            reply_markup=back_menu_kb(),
        )
        return

    await call.message.answer(
        f"Свободные слоты на {day_str}:",
        reply_markup=slots_kb(slots),
    )


@router.callback_query(F.data.startswith("slot:"))
async def choose_slot(call: CallbackQuery):
    await call.answer()
    slot_id = int(call.data.split(":", 1)[1])

    res = await db.create_booking(
        tg_id=call.from_user.id,
        full_name=call.from_user.full_name,
        slot_id=slot_id,
    )

    await _safe_delete(call.message)

    if res == "ok":
        text = "✅ Вы успешно записаны!"
    elif res == "user_has_booking":
        text = "У вас уже есть активная запись. Сначала отмените её."
    elif res == "slot_taken":
        text = "Этот слот уже заняли. Выберите другой."
    elif res == "slot_closed":
        text = "Этот слот закрыт."
    else:
        text = "Слот не найден."

    await call.message.answer(text, reply_markup=back_menu_kb())


@router.callback_query(F.data == "my")
async def my_booking(call: CallbackQuery):
    await call.answer()
    row = await db.get_active_booking_by_tg(call.from_user.id)

    await _safe_delete(call.message)

    if not row:
        await call.message.answer(
            "Активной записи нет.",
            reply_markup=back_menu_kb(),
        )
        return

    starts = row["starts_at"].strftime("%Y-%m-%d %H:%M")
    await call.message.answer(
        f"Ваша запись: {starts}",
        reply_markup=back_menu_kb(),
    )


@router.callback_query(F.data == "cancel")
async def cancel_booking(call: CallbackQuery):
    await call.answer()
    ok = await db.cancel_active_booking(call.from_user.id)

    await _safe_delete(call.message)

    if ok:
        text = "❌ Запись отменена."
    else:
        text = "Активной записи нет."

    await call.message.answer(text, reply_markup=back_menu_kb())


@router.callback_query(F.data == "back:menu")
async def back_menu(call: CallbackQuery, config):
    await call.answer()
    await _safe_delete(call.message)

    admin = is_admin(call.from_user.id, config.admin_ids)
    text = "Админ-меню:" if admin else "Клиентское меню:"
    await call.message.answer(
        text,
        reply_markup=main_menu(is_admin=admin),
    )