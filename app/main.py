import asyncio
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, BotCommandScopeDefault, BotCommandScopeChat
from loguru import logger

from app.middlewares.throttling import ThrottlingMiddleware
from app.core.config import settings
from app.db.session import engine
from app.middlewares.db import DbSessionMiddleware
from app.handlers import start, payment, admin
from app.services.scheduler import setup_scheduler

async def health_check(request: web.Request) -> web.Response:
    return web.Response(text="OK")

async def start_health_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 8000)
    await site.start()
    logger.info("Health-check сервер запущен на порту 8000")
    return runner

async def set_bot_commands(bot: Bot):
    user_commands = [
        BotCommand(command="start", description="Главное меню и оплата"),
        BotCommand(command="status", description="Проверить статус подписки"),
        BotCommand(command="support", description="Написать в поддержку"),
    ]
    await bot.set_my_commands(user_commands, scope=BotCommandScopeDefault())

    admin_commands = user_commands + [
        BotCommand(command="admin", description="Панель администратора"),
        BotCommand(command="test_pay", description="Тестовая оплата"),
    ]
    for admin_id in settings.ADMIN_IDS:
        try:
            await bot.set_my_commands(
                admin_commands,
                scope=BotCommandScopeChat(chat_id=admin_id)
            )
        except Exception:
            pass

async def main():
    logger.add("logs/bot.log", rotation="10 MB", retention="14 days", level="INFO", enqueue=True)

    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher()

    # Ставим антифлуд и БД только на сообщения и кнопки (pre_checkout пройдет без задержек)
    dp.message.outer_middleware(ThrottlingMiddleware(rate_limit=1.0))
    dp.callback_query.outer_middleware(ThrottlingMiddleware(rate_limit=1.0))

    dp.message.middleware(DbSessionMiddleware())
    dp.callback_query.middleware(DbSessionMiddleware())

    dp.include_routers(start.router, payment.router, admin.router)

    scheduler = setup_scheduler(bot)
    scheduler.start()

    health_runner = await start_health_server()

    try:
        await set_bot_commands(bot)
        logger.info("Бот запущен и готов принимать оплату в Telegram Stars...")
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await health_runner.cleanup()
        scheduler.shutdown()
        await engine.dispose()
        logger.info("Бот остановлен, соединения с PostgreSQL закрыты.")

if __name__ == "__main__":
    asyncio.run(main())
