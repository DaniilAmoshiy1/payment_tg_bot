from aiogram import Bot
from loguru import logger

from app.core.config import settings

async def create_one_time_invite(bot: Bot) -> str:
    invite = await bot.create_chat_invite_link(
        chat_id=settings.CHANNEL_ID,
        member_limit=1
    )
    return invite.invite_link

async def kick_user_from_channel(bot: Bot, user_id: int) -> None:
    try:
        await bot.ban_chat_member(chat_id=settings.CHANNEL_ID, user_id=user_id)
        await bot.unban_chat_member(chat_id=settings.CHANNEL_ID, user_id=user_id)
        logger.info(f'Пользователь {user_id} исключен из канала по истечении подписки.')
    except Exception as e:
        logger.error(f'Ошибка при удалении пользователя {user_id}: {e}')
