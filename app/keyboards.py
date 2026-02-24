from datetime import date, timedelta
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu(is_admin: bool):
    kb = InlineKeyboardBuilder()
    if is_admin:
        kb.button(text="⚙️ Создать слоты", callback_data="admin:genslots")
        kb.button(text="📋 Записи", callback_data="admin:bookings")
    else:
        kb.button(text="🗓 Записаться", callback_data="book")
        kb.button(text="📌 Моя запись", callback_data="my")
        kb.button(text="❌ Отменить", callback_data="cancel")
    kb.adjust(1)
    return kb.as_markup()


def days_kb(days_ahead: int = 7):
    kb = InlineKeyboardBuilder()
    today = date.today()
    for i in range(days_ahead):
        d = today + timedelta(days=i)
        kb.button(text=d.isoformat(), callback_data=f"day:{d.isoformat()}")
    kb.adjust(2)
    return kb.as_markup()


def admin_days_kb(action: str, days_ahead: int = 7):
    """
    action: 'genslots' или 'bookings'
    """
    kb = InlineKeyboardBuilder()
    today = date.today()
    for i in range(days_ahead):
        d = today + timedelta(days=i)
        kb.button(
            text=d.isoformat(),
            callback_data=f"admin:{action}:{d.isoformat()}",
        )
    kb.adjust(2)
    return kb.as_markup()


def slots_kb(slots):
    kb = InlineKeyboardBuilder()
    for s in slots:
        t = s["starts_at"].strftime("%H:%M")
        kb.button(text=t, callback_data=f"slot:{s['id']}")
    kb.adjust(3)
    kb.button(text="⬅️ Назад", callback_data="back:menu")
    kb.adjust(3)
    return kb.as_markup()


def back_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ В меню", callback_data="back:menu")
    return kb.as_markup()