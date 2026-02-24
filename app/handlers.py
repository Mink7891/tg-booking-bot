from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from app.keyboards import main_menu

router = Router()

@router.message(CommandStart())
async def start(message: Message):
    cfg = message.bot.dispatcher["config"] if hasattr(message.bot, "dispatcher") else None
    await message.answer("Меню:", reply_markup=main_menu(is_admin=False))

@router.callback_query(F.data == "book")
async def book_stub(call: CallbackQuery):
    await call.answer()
    await call.message.answer("Функция записи будет добавлена в следующих фиксациях.")