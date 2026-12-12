from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy import desc, func

from app.db.models import User, Subscription, Payment

class DatabaseRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert_user(self, user_id: int, full_name: str, username: str | None) -> None:
        stmt = pg_insert(User).values(
            id=user_id,
            full_name=full_name,
            username=username
        ).on_conflict_do_update(
            index_elements=[User.id],
            set_={"full_name": full_name, "username": username}
        )
        await self.session.execute(stmt)
        await self.session.commit()

    async def get_user_subscription(self, user_id: int) -> Subscription | None:
        stmt = select(Subscription).where(Subscription.user_id == user_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def process_star_payment(
        self,
        user_id: int,
        charge_id: str,
        amount_xtr: int,
        expires_at: datetime,
        is_recurring: bool
    ) -> Subscription:
        payment = Payment(
            user_id=user_id,
            telegram_charge_id=charge_id,
            amount_xtr=amount_xtr,
            is_recurring=is_recurring
        )
        self.session.add(payment)

        sub = await self.get_user_subscription(user_id)

        if not sub:
            sub = Subscription(user_id=user_id, is_active=True, expires_at=expires_at)
            self.session.add(sub)
        else:
            sub.is_active = True
            sub.expires_at = expires_at

        await self.session.commit()
        return sub

    async def get_expired_subscriptions(self) -> list[Subscription]:
        now = datetime.now(timezone.utc)
        stmt = select(Subscription).where(
            Subscription.is_active == True,
            Subscription.expires_at <= now
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def deactivate_subscription(self, sub_id: int) -> None:
        sub = await self.session.get(Subscription, sub_id)
        if sub:
            sub.is_active = False
            await self.session.commit()

    async def get_stats(self) -> tuple[int, int, int]:
        now = datetime.now(timezone.utc)
        total_users = (await self.session.execute(select(func.count(User.id)))).scalar() or 0
        active_subs = (await self.session.execute(
            select(func.count(Subscription.id)).where(
                Subscription.is_active == True,
                Subscription.expires_at > now
            )
        )).scalar() or 0
        total_stars = (await self.session.execute(
            select(func.sum(Payment.amount_xtr)).where(Payment.is_refunded == False)
        )).scalar() or 0
        return total_users, active_subs, total_stars

    async def get_recent_payments(self, limit: int = 8) -> list[Payment]:
        stmt = (
            select(Payment)
            .where(Payment.is_refunded == False)
            .order_by(desc(Payment.created_at))
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_payment_by_id(self, payment_id: int) -> Payment | None:
        return await self.session.get(Payment, payment_id)

    async def mark_payment_refunded_and_cancel_sub(self, payment_id: int) -> int | None:
        payment = await self.session.get(Payment, payment_id)
        if not payment or payment.is_refunded:
            return None

        payment.is_refunded = True
        sub = await self.get_user_subscription(payment.user_id)
        if sub:
            sub.is_active = False

        await self.session.commit()
        return payment.user_id
