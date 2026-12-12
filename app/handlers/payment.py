from datetime import datetime, timezone, timedelta
from aiogram import Router, F, Bot
from aiogram.types import (
    Message,
    CallbackQuery,
    LabeledPrice,
    PreCheckoutQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from app.core.config import settings
from app.db.repository import DatabaseRepository
from app.services.channel import create_one_time_invite

router = Router()


@router.callback_query(F.data == "buy_subscription")
async def send_star_invoice(callback: CallbackQuery, bot: Bot):
    await callback.answer()

    invoice_link = await bot.create_invoice_link(
        title="Подписка на закрытый канал",
        description="Доступ в приватный канал на 30 дней с автопродлением.",
        payload="channel_sub_30d",
        currency="XTR",
        prices=[LabeledPrice(label="Подписка (30 дней)", amount=settings.SUB_PRICE_XTR)],
        subscription_period=2592000,  # 30 дней в секундах
    )

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"Оплатить {settings.SUB_PRICE_XTR} ⭐️", url=invoice_link)]
        ]
    )

    await callback.message.answer(
        "Нажмите на кнопку ниже, чтобы оформить ежемесячную подписку:",
        reply_markup=keyboard,
    )
