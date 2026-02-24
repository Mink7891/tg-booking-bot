from aiogram.utils.keyboard import InlineKeyboardBuilder

def main_menu(is_admin: bool):
    kb = InlineKeyboardBuilder()
    kb.button(text="🗓 Записаться", callback_data="book")
    kb.button(text="📌 Моя запись", callback_data="my")
    kb.button(text="❌ Отменить", callback_data="cancel")
    if is_admin:
        kb.button(text="⚙️ Админ: создать слоты", callback_data="admin_genslots")
        kb.button(text="📋 Админ: записи", callback_data="admin_bookings")
    kb.adjust(1)
    return kb.as_markup()