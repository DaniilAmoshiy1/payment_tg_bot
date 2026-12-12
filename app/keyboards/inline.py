from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from app.core.config import settings

def get_main_keyboard(is_active: bool = False) -> InlineKeyboardMarkup:
    btn_text = (
        f"Продлить подписку ({settings.SUB_PRICE_XTR} ⭐️)"
        if is_active
        else f"Оформить подписку ({settings.SUB_PRICE_XTR} ⭐️ / мес)"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=btn_text, callback_data="buy_subscription")],
            [InlineKeyboardButton(text="Статус подписки", callback_data="check_status")],
        ]
    )
