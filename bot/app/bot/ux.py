from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select

from app.db.models import QuotaUsage, User
from app.services.accounts import AccountService, utcnow
from app.services.bot_settings import format_ux, get_int_setting, get_setting
from .reply import send_text


async def premium_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    async with context.application.bot_data["session_factory"]() as session:
        text = await format_ux(session, "premium_page")
    await send_text(
        update.effective_message,
        text or "Offre Premium — contactez l'administrateur.",
        session_factory=context.application.bot_data["session_factory"],
        html=True,
    )


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user:
        return
    settings = context.application.bot_data["settings"]
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        from app.services import classic_policy as cp
        from app.services.quota import QuotaService
        plus = await accounts.is_premium_plus(session, user.id)
        premium = await accounts.is_premium(session, user.id)
        dev = await accounts.is_dev(session, user.id)
        plan = cp.PLAN_PLUS if plus else (cp.PLAN_PREMIUM if premium else cp.PLAN_FREE)
        qkey, dkey = cp.QUOTA_KEYS[plan], cp.DAYS_KEYS[plan]
        quota_limit = cp.parse_quota(await get_setting(session, qkey), cp.DEFAULTS[qkey])
        days = cp.parse_days(await get_setting(session, dkey), cp.DEFAULTS[dkey])
        used = await QuotaService(0).used_in_window(session, user.id, cp.WINDOW_DAYS)

        if plus:
            tier = f"PREMIUM PLUS (jusqu'au {plus.expires_at.strftime('%d/%m/%Y')})"
            ssh_note = "Serveurs : VIP jusqu'à 10 Gbps"
        elif premium:
            tier = f"PREMIUM (jusqu'au {premium.expires_at.strftime('%d/%m/%Y')})"
            ssh_note = "Serveurs : haute vitesse jusqu'à 10 Gbps"
        else:
            tier = "GRATUIT"
            ssh_note = "Serveurs : standard"
        dev_note = " · DEV" if dev else ""

        lines = [
            f"👤 Compte : <b>{tier}</b>{dev_note}",
            (f"📊 Fichiers cette semaine : <b>{used}</b> (illimité)" if quota_limit is None
             else f"📊 Fichiers cette semaine : <b>{used}/{quota_limit}</b> (reste {max(0, quota_limit - used)})"),
            (f"⏱ Durée des fichiers : <b>durée maximale (moins de 4 jours)</b>" if plan == cp.PLAN_PLUS
             else f"⏱ Durée des fichiers : <b>{'sans expiration' if days == 0 else f'{days * 24} h'}</b>"),
            f"🖥 {ssh_note}",
        ]
        if plan == cp.PLAN_FREE:
            lines.append("\n⭐ Passez Premium → /premium")
    await send_text(
        update.effective_message,
        "\n".join(lines),
        session_factory=context.application.bot_data["session_factory"],
        html=True,
    )
