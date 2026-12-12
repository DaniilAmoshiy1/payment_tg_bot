import time
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update, User
from loguru import logger
from app.core.config import settings


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self, rate_limit: float = 1.0):
        self.rate_limit = rate_limit
        self.users_last_request: Dict[int, float] = {}

    async def __call__(
            self,
            handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
            event: TelegramObject,
            data: Dict[str, Any]
    ) -> Any:
        user: User | None = data.get("event_from_user")

        # Исключение для администратора: лимиты не применяются
        if user and user.id in settings.ADMIN_IDS:
            return await handler(event, data)

        if user:
            now = time.monotonic()
            last_time = self.users_last_request.get(user.id, 0.0)

            if now - last_time < self.rate_limit:
                logger.warning(f"[АНТИФЛУД] Заблокирован спам-запрос от user_id={user.id}")
                if isinstance(event, Update) and event.callback_query:
                    try:
                        await event.callback_query.answer()
                    except Exception:
                        pass
                return None

            self.users_last_request[user.id] = now

        return await handler(event, data)
