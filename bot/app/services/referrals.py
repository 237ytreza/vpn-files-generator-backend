from __future__ import annotations

import secrets
import string
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Referral, ReferralCode, ReferralRewardLog
from app.services.accounts import AccountService, utcnow
from app.services.bot_settings import get_int_setting


def _month_key() -> str:
    return utcnow().strftime("%Y-%m")


def _gen_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "R" + "".join(secrets.choice(alphabet) for _ in range(7))


@dataclass
class ReferralConfig:
    batch_size: int = 5
    batch_reward_days: int = 3
    premium_batch_size: int = 5
    premium_batch_reward_days: int = 3
    referee_bonus_days: int = 3
    monthly_cap_days: int = 20


async def load_config(session: AsyncSession) -> ReferralConfig:
    return ReferralConfig(
        batch_size=await get_int_setting(session, "ref_batch_size", 5),
        batch_reward_days=await get_int_setting(session, "ref_batch_days", 3),
        premium_batch_size=await get_int_setting(session, "ref_premium_batch_size", 5),
        premium_batch_reward_days=await get_int_setting(session, "ref_premium_batch_days", 3),
        referee_bonus_days=await get_int_setting(session, "ref_referee_days", 3),
        monthly_cap_days=await get_int_setting(session, "ref_monthly_cap_days", 20),
    )


async def get_or_create_code(session: AsyncSession, telegram_id: int) -> ReferralCode:
    row = await session.scalar(select(ReferralCode).where(ReferralCode.telegram_id == telegram_id))
    if row:
        return row
    for _ in range(8):
        code = _gen_code()
        exists = await session.scalar(select(ReferralCode).where(ReferralCode.code == code))
        if not exists:
            row = ReferralCode(telegram_id=telegram_id, code=code)
            session.add(row)
            await session.flush()
            return row
    raise RuntimeError("Impossible de générer un code de parrainage")


async def resolve_code(session: AsyncSession, code: str) -> ReferralCode | None:
    code = (code or "").strip().upper()
    if not code:
        return None
    return await session.scalar(select(ReferralCode).where(ReferralCode.code == code))


async def months_rewarded_days(session: AsyncSession, telegram_id: int) -> int:
    ym = _month_key()
    total = await session.scalar(
        select(func.coalesce(func.sum(ReferralRewardLog.days), 0)).where(
            ReferralRewardLog.telegram_id == telegram_id,
            ReferralRewardLog.year_month == ym,
        )
    )
    return int(total or 0)


async def _credit_days(
    session: AsyncSession,
    telegram_id: int,
    days: int,
    reason: str,
    cfg: ReferralConfig,
) -> int:
    """Crédite des jours en respectant le plafond mensuel. Retourne les jours réellement donnés."""
    if days <= 0:
        return 0
    used = await months_rewarded_days(session, telegram_id)
    remaining = max(0, cfg.monthly_cap_days - used)
    grant = min(days, remaining)
    if grant <= 0:
        return 0
    accounts = AccountService()
    await accounts.extend_premium(session, telegram_id, grant, created_by=0)
    session.add(
        ReferralRewardLog(
            telegram_id=telegram_id,
            days=grant,
            reason=reason,
            year_month=_month_key(),
        )
    )
    await session.flush()
    return grant


async def register_referral(
    session: AsyncSession, referrer_id: int, referee_id: int, code: str
) -> tuple[bool, str, int]:
    """
    Lie filleul → parrain. Retourne (ok, message, jours_offerts_au_filleul).
    """
    if referrer_id == referee_id:
        return False, "Auto-parrainage interdit.", 0
    existing = await session.scalar(select(Referral).where(Referral.referee_id == referee_id))
    if existing:
        return False, "Ce compte a déjà un parrain.", 0

    cfg = await load_config(session)
    session.add(
        Referral(
            referrer_id=referrer_id,
            referee_id=referee_id,
            code=code,
            status="started",
        )
    )
    await session.flush()

    referee_days = 0
    if cfg.referee_bonus_days > 0:
        # Bonus filleul : hors plafond parrain, mais on logue aussi pour audit
        accounts = AccountService()
        await accounts.extend_premium(session, referee_id, cfg.referee_bonus_days, created_by=0)
        session.add(
            ReferralRewardLog(
                telegram_id=referee_id,
                days=cfg.referee_bonus_days,
                reason="referee_bonus",
                year_month=_month_key(),
            )
        )
        referee_days = cfg.referee_bonus_days

    # Récompense batch parrain (tous les N filleuls)
    started_count = await session.scalar(
        select(func.count()).select_from(Referral).where(Referral.referrer_id == referrer_id)
    )
    started_count = int(started_count or 0)
    granted_referrer = 0
    if cfg.batch_size > 0 and started_count > 0 and started_count % cfg.batch_size == 0:
        granted_referrer = await _credit_days(
            session, referrer_id, cfg.batch_reward_days, "batch_referrals", cfg
        )

    msg = "Parrainage enregistré."
    if referee_days:
        msg += f" Tu reçois {referee_days} jour(s) Premium."
    if granted_referrer:
        msg += f" (Parrain crédité de {granted_referrer} j.)"
    return True, msg, referee_days


async def mark_referee_premium(session: AsyncSession, referee_id: int) -> int:
    """Quand un filleul passe Premium (ex. /addpremium), compte pour le batch premium du parrain."""
    ref = await session.scalar(select(Referral).where(Referral.referee_id == referee_id))
    if ref is None:
        return 0
    if ref.status == "premium_converted" and ref.premium_at:
        return 0
    ref.status = "premium_converted"
    ref.premium_at = utcnow()
    await session.flush()

    cfg = await load_config(session)
    premium_count = await session.scalar(
        select(func.count())
        .select_from(Referral)
        .where(Referral.referrer_id == ref.referrer_id, Referral.status == "premium_converted")
    )
    premium_count = int(premium_count or 0)
    if cfg.premium_batch_size > 0 and premium_count % cfg.premium_batch_size == 0:
        return await _credit_days(
            session, ref.referrer_id, cfg.premium_batch_reward_days, "batch_premium_refs", cfg
        )
    return 0


async def stats_for(session: AsyncSession, telegram_id: int) -> dict:
    total = await session.scalar(
        select(func.count()).select_from(Referral).where(Referral.referrer_id == telegram_id)
    )
    premium = await session.scalar(
        select(func.count())
        .select_from(Referral)
        .where(Referral.referrer_id == telegram_id, Referral.status == "premium_converted")
    )
    month_days = await months_rewarded_days(session, telegram_id)
    cfg = await load_config(session)
    return {
        "total": int(total or 0),
        "premium": int(premium or 0),
        "month_days": month_days,
        "month_cap": cfg.monthly_cap_days,
        "batch_size": cfg.batch_size,
        "batch_days": cfg.batch_reward_days,
        "premium_batch_size": cfg.premium_batch_size,
        "premium_batch_days": cfg.premium_batch_reward_days,
        "referee_days": cfg.referee_bonus_days,
    }
