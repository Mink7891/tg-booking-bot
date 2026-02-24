from datetime import date, timedelta
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from app.keyboards import main_menu

router = Router()

def is_admin(tg_id: int, admin_ids: set[int]) -> bool:
    return tg_id in admin_ids

@router.message(CommandStart())
async def start(message: Message, config):
    await message.answer(
        "Меню:",
        reply_markup=main_menu(is_admin=is_admin(message.from_user.id, config.admin_ids))
    )

@router.callback_query(F.data == "my")
async def my_stub(call: CallbackQuery):
    await call.answer()
    await call.message.answer("Просмотр записи добавим в следующем коммите.")

@router.callback_query(F.data == "cancel")
async def cancel_stub(call: CallbackQuery):
    await call.answer()
    await call.message.answer("Отмена записи добавим в следующем коммите.")

@router.callback_query(F.data == "admin_genslots")
async def admin_stub(call: CallbackQuery, config):
    await call.answer()
    if not is_admin(call.from_user.id, config.admin_ids):
        await call.message.answer("Нет прав администратора.")
        return
    await call.message.answer("Админ-функции добавим в следующем коммите.")