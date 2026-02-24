import asyncio

from aiogram import Bot, Dispatcher

from app import db
from app.config import load_config
from app.handlers import router


async def main():
    cfg = load_config()
    await db.init(cfg.database_url)

    bot = Bot(token=cfg.bot_token)
    dp = Dispatcher()
    dp["config"] = cfg
    dp.include_router(router)

    await dp.start_polling(bot, config=cfg)


if __name__ == "__main__":
    asyncio.run(main())
