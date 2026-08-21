import asyncio
import logging

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import settings
from bot.di import build_airtable, build_google_sheets, build_redis_kv
from bot.handlers import profile_quick, start


async def main() -> None:
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=MemoryStorage())

    async with aiohttp.ClientSession() as session:
        airtable = await build_airtable(session)
        redis_kv = await build_redis_kv()
        google_sheets = await build_google_sheets()
        dp["airtable"] = airtable
        dp["redis_kv"] = redis_kv
        dp["google_sheets"] = google_sheets
        dp["session"] = session

        dp.include_router(start.router)
        dp.include_router(profile_quick.router)

        await dp.start_polling(
            bot,
            airtable=airtable,
            redis_kv=redis_kv,
            google_sheets=google_sheets,
            session=session,
        )


if __name__ == "__main__":
    asyncio.run(main())
