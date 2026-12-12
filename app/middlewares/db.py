import asyncio
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from app.db.session import async_session_maker
from app.db.repository import DatabaseRepository

DB_SEMAPHORE = asyncio.Semaphore(40)

class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        async with DB_SEMAPHORE:
            async with async_session_maker() as session:
                data['repo'] = DatabaseRepository(session)
                return await handler(event, data)
