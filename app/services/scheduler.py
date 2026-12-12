import logging

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.db.session import async_session_maker
from app.db.repository import DatabaseRepository
from app.services.channel import kick_user_from_channel


logger = logging.getLogger(__name__)


async def check_subscriptions_task(bot: Bot):
    async with async_session_maker() as session:
        repo = DatabaseRepository(session)

        expired_subs = await repo.get_expired_subscriptions()

        for sub in expired_subs:
            try:
                await kick_user_from_channel(bot, sub.user_id)
                await repo.deactivate_subscription(sub.id)

                try:
                    await bot.send_message(
                        sub.user_id,
                        'Срок вашей подписки истек, доступ к каналу закрыт. '
                        'Оформить новую подписку можно через /start.'
                    )
                except (TelegramForbiddenError, TelegramBadRequest) as error:
                    logger.warning(
                        'Не удалось отправить уведомление пользователю %s: %s',
                        sub.user_id,
                        error
                    )

            except Exception:
                logger.exception(
                    'Ошибка обработки подписки %s пользователя %s',
                    sub.id,
                    sub.user_id
                )


def setup_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()

    scheduler.add_job(
        check_subscriptions_task,
        'interval',
        minutes=30,
        args=[bot]
    )

    return scheduler