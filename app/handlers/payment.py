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
from loguru import logger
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

@router.pre_checkout_query()
async def approve_pre_checkout(query: PreCheckoutQuery):
    logger.info(f"Подтверждение платежа pre_checkout от user_id={query.from_user.id}")
    await query.answer(ok=True)

@router.message(F.successful_payment)
async def handle_successful_payment(message: Message, bot: Bot, repo: DatabaseRepository):
    payment = message.successful_payment
    user = message.from_user

    logger.info(f"Успешная оплата {payment.total_amount} XTR от user_id={user.id}")
    await repo.upsert_user(user.id, user.full_name, user.username)

    if payment.subscription_expiration_date:
        expires_at = datetime.fromtimestamp(payment.subscription_expiration_date, tz=timezone.utc)
    else:
        expires_at = datetime.now(timezone.utc) + timedelta(days=30)

    await repo.process_star_payment(
        user_id=user.id,
        charge_id=payment.telegram_payment_charge_id,
        amount_xtr=payment.total_amount,
        expires_at=expires_at,
        is_recurring=bool(payment.is_recurring)
    )

    if payment.is_first_recurring or not payment.is_recurring:
        invite_link = await create_one_time_invite(bot)
        await message.answer(
            f"Оплата прошла успешно! Подписка активна до {expires_at.strftime('%d.%m.%Y %H:%M')} UTC.\n\n"
            f"Ваша персональная одноразовая ссылка для входа:\n{invite_link}"
        )
    else:
        await message.answer(
            f"Подписка автоматически продлена до {expires_at.strftime('%d.%m.%Y %H:%M')} UTC!"
        )
