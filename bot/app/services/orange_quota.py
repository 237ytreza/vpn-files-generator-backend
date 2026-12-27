"""Quota Orange indépendant de /gen — fenêtre glissante 7 jours."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import OrangeQuotaEvent
from app.services.accounts import AccountService
from app.services.bot_settings import get_int_setting, get_setting

WINDOW = timedelta(days=7)

PLAN_FREE = "free"
PLAN_PREMIUM = "premium"
PLAN_PLUS = "premiumplus"
PLAN_EXEMPT = "exempt"


@dataclass
class OrangeQuotaStatus:
    plan: str
    limit: int
    used: int
    remaining: int
    allowed: bool
    limit_plus: int  # pour messages d'upgrade


async def resolve_plan(session: AsyncSession, telegram_id: int, admin_ids: set[int]) -> str:
    accounts = AccountService()
    if telegram_id in admin_ids:
        return PLAN_EXEMPT
    # DEV non exempt du quota Orange
    if await accounts.is_premium_plus(session, telegram_id):
        return PLAN_PLUS
    if await accounts.is_premium(session, telegram_id):
        return PLAN_PREMIUM
    return PLAN_FREE


async def count_used(session: AsyncSession, telegram_id: int, now: datetime | None = None) -> int:
    now = now or datetime.utcnow()
    cutoff = now - WINDOW
    n = await session.scalar(
        select(func.count())
        .select_from(OrangeQuotaEvent)
        .where(OrangeQuotaEvent.telegram_id == telegram_id)
        .where(OrangeQuotaEvent.created_at >= cutoff)
    )
    return int(n or 0)


async def get_status(
    session: AsyncSession,
    telegram_id: int,
    admin_ids: set[int],
) -> OrangeQuotaStatus:
    plan = await resolve_plan(session, telegram_id, admin_ids)
    limit_free = await get_int_setting(session, "orange_quota_free", 1)
    limit_prem = await get_int_setting(session, "orange_quota_premium", 3)
    limit_plus = await get_int_setting(session, "orange_quota_premiumplus", 21)
    if plan == PLAN_EXEMPT:
        return OrangeQuotaStatus(plan, 999999, 0, 999999, True, limit_plus)
    limit = {
        PLAN_FREE: limit_free,
        PLAN_PREMIUM: limit_prem,
        PLAN_PLUS: limit_plus,
    }[plan]
    used = await count_used(session, telegram_id)
    remaining = max(0, limit - used)
    return OrangeQuotaStatus(plan, limit, used, remaining, remaining > 0, limit_plus)


async def record_use(session: AsyncSession, telegram_id: int, source: str) -> None:
    session.add(
        OrangeQuotaEvent(telegram_id=telegram_id, source=source, created_at=datetime.utcnow())
    )
    await session.flush()


async def format_remaining_msg(session: AsyncSession, st: OrangeQuotaStatus) -> str:
    tpl = await get_setting(session, "orange_msg_remaining")
    if not tpl:
        tpl = (
            "🍊 Orange — reste {remaining}/{limit} (7 derniers jours).\n"
            "⭐ Envie de plus ? Passe au plan supérieur → /premium"
        )
    return tpl.format(
        remaining=st.remaining,
        limit=st.limit,
        used=st.used,
        plan=st.plan,
        limit_plus=st.limit_plus,
    )


async def format_block_msg(session: AsyncSession, st: OrangeQuotaStatus) -> str:
    if st.plan == PLAN_FREE:
        key = "orange_msg_block_free"
        default = (
            "⛔ Quota Orange gratuit atteint ({used}/{limit} sur 7 jours).\n\n"
            "⭐ Premium : plus de fichiers Orange, configs prioritaires.\n"
            "Contacte l'admin ou → /premium"
        )
    elif st.plan == PLAN_PREMIUM:
        key = "orange_msg_block_premium"
        default = (
            "⛔ Quota Orange Premium atteint ({used}/{limit} sur 7 jours).\n\n"
            "🚀 Premium Plus : jusqu'à {limit_plus} fichiers / 7 jours.\n"
            "Contacte l'admin pour upgrader."
        )
    else:
        key = "orange_msg_block_plus"
        default = (
            "⛔ Quota Orange Premium Plus atteint ({used}/{limit} sur 7 jours).\n"
            "Réessaie un peu plus tard ou contacte l'admin."
        )
    tpl = await get_setting(session, key) or default
    return tpl.format(
        remaining=st.remaining,
        limit=st.limit,
        used=st.used,
        plan=st.plan,
        limit_plus=st.limit_plus,
    )
