from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.db.models import QuotaUsage


@dataclass(frozen=True, slots=True)
class QuotaDecision:
    allowed: bool
    used: int
    limit: int
    remaining: int


class QuotaService:
    def __init__(self, default_limit: int) -> None:
        if default_limit < 0:
            raise ValueError("La limite quotidienne ne peut pas être négative")
        self.default_limit = default_limit

    async def consume(self, session: AsyncSession, telegram_id: int, limit: int | None = None, usage_date: date | None = None) -> QuotaDecision:
        quota_limit = self.default_limit if limit is None else limit
        today = usage_date or datetime.now(timezone.utc).date()
        if quota_limit <= 0:
            return QuotaDecision(False, 0, quota_limit, 0)

        # Mise à jour conditionnelle atomique : deux requêtes concurrentes ne
        # peuvent pas dépasser la limite, même si elles lisent simultanément.
        predicate = (QuotaUsage.telegram_id == telegram_id, QuotaUsage.usage_date == today)
        updated = await session.execute(
            update(QuotaUsage)
            .where(*predicate, QuotaUsage.count < quota_limit)
            .values(count=QuotaUsage.count + 1)
        )
        if updated.rowcount:
            result = await session.execute(select(QuotaUsage).where(*predicate))
            usage = result.scalar_one()
            return QuotaDecision(True, usage.count, quota_limit, max(0, quota_limit - usage.count))

        # Première consommation : deux sessions peuvent tenter l’INSERT. Le
        # savepoint permet de récupérer proprement une violation UNIQUE.
        try:
            async with session.begin_nested():
                session.add(QuotaUsage(telegram_id=telegram_id, usage_date=today, count=1))
                await session.flush()
            return QuotaDecision(True, 1, quota_limit, max(0, quota_limit - 1))
        except IntegrityError:
            updated = await session.execute(
                update(QuotaUsage)
                .where(*predicate, QuotaUsage.count < quota_limit)
                .values(count=QuotaUsage.count + 1)
            )
        result = await session.execute(select(QuotaUsage).where(QuotaUsage.telegram_id == telegram_id, QuotaUsage.usage_date == today))
        usage = result.scalar_one_or_none()
        used = usage.count if usage else 0
        allowed = bool(updated.rowcount)
        return QuotaDecision(allowed, used, quota_limit, max(0, quota_limit - used))


    async def used_in_window(self, session: AsyncSession, telegram_id: int, days: int = 7, today: date | None = None) -> int:
        """Nombre de générations sur les `days` derniers jours (aujourd'hui inclus)."""
        today = today or datetime.now(timezone.utc).date()
        start = today - timedelta(days=days - 1)
        total = await session.scalar(
            select(func.coalesce(func.sum(QuotaUsage.count), 0))
            .where(QuotaUsage.telegram_id == telegram_id, QuotaUsage.usage_date >= start)
        )
        return int(total or 0)

    async def consume_weekly(
        self, session: AsyncSession, telegram_id: int, limit: int | None, days: int = 7, today: date | None = None
    ) -> QuotaDecision:
        """Quota glissant sur `days` jours. limit=None => illimité (compté pour l'historique)."""
        today = today or datetime.now(timezone.utc).date()
        used = await self.used_in_window(session, telegram_id, days, today)
        if limit is not None and used >= limit:
            return QuotaDecision(False, used, limit, 0)
        await self.consume(session, telegram_id, limit=10**9, usage_date=today)
        used += 1
        lim = limit if limit is not None else -1
        return QuotaDecision(True, used, lim, -1 if limit is None else max(0, limit - used))
