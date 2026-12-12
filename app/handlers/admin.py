from datetime import datetime, timezone, timedelta
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from app.core.config import settings
from app.db.repository import DatabaseRepository
from app.services.channel import create_one_time_invite, kick_user_from_channel

router = Router()

# Фильтр авторизации для всех админов из списка
router.message.filter(F.from_user.id.in_(settings.ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(settings.ADMIN_IDS))



def get_admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
            [InlineKeyboardButton(text="💸 Последние платежи (Возврат)", callback_data="admin_payments")],
        ]
    )


@router.message(Command("admin"))
async def cmd_admin(message: Message):
    await message.answer("Панель администратора:", reply_markup=get_admin_keyboard())


@router.callback_query(F.data == "admin_stats")
async def cb_admin_stats(callback: CallbackQuery, repo: DatabaseRepository):
    await callback.answer()
    users_cnt, subs_cnt, stars_sum = await repo.get_stats()
    await callback.message.edit_text(
        f"📊 **Статистика бота:**\n\n"
        f"👥 Всего пользователей в БД: **{users_cnt}**\n"
        f"✅ Активных подписок: **{subs_cnt}**\n"
        f"⭐️ Заработано (без учета возвратов): **{stars_sum} ⭐️**",
        parse_mode="Markdown",
        reply_markup=get_admin_keyboard()
    )


@router.callback_query(F.data == "admin_payments")
async def cb_admin_payments(callback: CallbackQuery, repo: DatabaseRepository):
    await callback.answer()
    payments = await repo.get_recent_payments(limit=8)

    if not payments:
        await callback.message.edit_text(
            "Активных платежей для возврата пока нет.",
            reply_markup=get_admin_keyboard()
        )
        return

    buttons = []
    for p in payments:
        date_str = p.created_at.strftime("%d.%m %H:%M")
        btn_text = f"Вернуть {p.amount_xtr}⭐️ | ID:{p.user_id} ({date_str})"
        buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"ask_refund_{p.id}")])

    buttons.append([InlineKeyboardButton(text="« Назад", callback_data="admin_back")])

    await callback.message.edit_text(
        "Выберите платеж, по которому нужно сделать возврат звезд и исключить пользователя из канала:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.callback_query(F.data == "admin_back")
async def cb_admin_back(callback: CallbackQuery):
    await callback.answer()
    await callback.message.edit_text("Панель администратора:", reply_markup=get_admin_keyboard())


@router.callback_query(F.data.startswith("ask_refund_"))
async def cb_ask_refund(callback: CallbackQuery, repo: DatabaseRepository):
    await callback.answer()
    payment_id = int(callback.data.split("_")[-1])
    payment = await repo.get_payment_by_id(payment_id)

    if not payment or payment.is_refunded:
        await callback.message.edit_text("Платеж не найден или уже возвращен.", reply_markup=get_admin_keyboard())
        return

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да, вернуть и кикнуть", callback_data=f"do_refund_{payment.id}")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_payments")],
        ]
    )
    await callback.message.edit_text(
        f"Подтвердите возврат **{payment.amount_xtr} ⭐️** пользователю `{payment.user_id}`.\n"
        f"Подписка будет отменена, а пользователь — удален из канала.",
        parse_mode="Markdown",
        reply_markup=kb
    )


@router.callback_query(F.data.startswith("do_refund_"))
async def cb_do_refund(callback: CallbackQuery, bot: Bot, repo: DatabaseRepository):
    await callback.answer()
    payment_id = int(callback.data.split("_")[-1])
    payment = await repo.get_payment_by_id(payment_id)

    if not payment or payment.is_refunded:
        await callback.message.edit_text("Платеж уже обработан.", reply_markup=get_admin_keyboard())
        return

    try:
        # 1. Делаем реальный возврат звезд через Telegram API (если это не тестовый платеж)
        if not payment.telegram_charge_id.startswith("test_charge_"):
            await bot.refund_star_payment(
                user_id=payment.user_id,
                telegram_payment_charge_id=payment.telegram_charge_id
            )

        # 2. Обновляем статус платежа и отключаем подписку в PostgreSQL
        await repo.mark_payment_refunded_and_cancel_sub(payment.id)

        # 3. Автоматически кикаем пользователя из закрытого канала
        await kick_user_from_channel(bot, payment.user_id)

        # 4. Уведомляем пользователя
        try:
            await bot.send_message(
                payment.user_id,
                f"Вам оформлен возврат средств ({payment.amount_xtr} ⭐️). Доступ к закрытому каналу прекращен."
            )
        except Exception:
            pass

        await callback.message.edit_text(
            f"✅ Возврат {payment.amount_xtr} ⭐️ выполнен, пользователь `{payment.user_id}` исключен из канала.",
            parse_mode="Markdown",
            reply_markup=get_admin_keyboard()
        )
    except Exception as e:
        await callback.message.edit_text(
            f"❌ Ошибка при возврате: `{e}`",
            parse_mode="Markdown",
            reply_markup=get_admin_keyboard()
        )


@router.message(Command("test_pay"))
async def cmd_test_pay(message: Message, bot: Bot, repo: DatabaseRepository):
    user = message.from_user
    await repo.upsert_user(user.id, user.full_name, user.username)

    expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    fake_charge_id = f"test_charge_{int(datetime.now(timezone.utc).timestamp())}"

    await repo.process_star_payment(
        user_id=user.id,
        charge_id=fake_charge_id,
        amount_xtr=settings.SUB_PRICE_XTR,
        expires_at=expires_at,
        is_recurring=False
    )

    invite_link = await create_one_time_invite(bot)
    await message.answer(
        f"[ТЕСТ] Оплата сымитирована!\n"
        f"Подписка активна до {expires_at.strftime('%d.%m.%Y %H:%M')} UTC.\n\n"
        f"Ваша одноразовая ссылка:\n{invite_link}"
    )
