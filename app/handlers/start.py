from datetime import datetime, timezone

from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery

from app.db.repository import DatabaseRepository
from app.keyboards.inline import get_main_keyboard
from app.core.config import settings

router = Router()


async def send_subscription_status(target: Message, user_id: int, repo: DatabaseRepository):
    sub = await repo.get_user_subscription(user_id)
    now = datetime.now(timezone.utc)

    if sub and sub.is_active and sub.expires_at > now:
        await target.answer(
            f'Ваша подписка **активна** до {sub.expires_at.strftime('%d.%m.%Y %H:%M')} UTC.',
            parse_mode='Markdown'
        )
    else:
        await target.answer(
            'У вас нет активной подписки. Нажмите кнопку оформления ниже, чтобы получить доступ.',
            reply_markup=get_main_keyboard(is_active=False)
        )


@router.message(CommandStart())
async def cmd_start(message: Message, repo: DatabaseRepository):
    user = message.from_user
    await repo.upsert_user(user.id, user.full_name, user.username)

    sub = await repo.get_user_subscription(user.id)
    now = datetime.now(timezone.utc)
    is_active = bool(sub and sub.is_active and sub.expires_at > now)

    text = (
        f'Привет, {user.first_name}!\n\n'
        'Здесь можно оформить ежемесячную подписку на наш закрытый канал за звёзды Telegram.'
    )
    await message.answer(text, reply_markup=get_main_keyboard(is_active))


@router.message(Command('status'))
async def cmd_status(message: Message, repo: DatabaseRepository):
    await send_subscription_status(message, message.from_user.id, repo)


@router.callback_query(F.data == 'check_status')
async def callback_status(callback: CallbackQuery, repo: DatabaseRepository):
    await callback.answer()
    await send_subscription_status(callback.message, callback.from_user.id, repo)

@router.message(Command("support"))
async def cmd_support(message: Message):
    await message.answer(
        f'Если у вас возникли вопросы по оплате или доступу в канал, напишите в поддержку: '
        f'{settings.SUPPORT_CONTACT} {settings.SUPPORT_CONTACT_2}'
    )
