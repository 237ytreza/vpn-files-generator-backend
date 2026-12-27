from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TelegramError

from app.db.models import Generation, GenerationStatus, RequiredChannel
from app.services.bot_settings import get_setting

FREE_TRIAL_GENERATIONS = 5


@dataclass
class ChannelCheckResult:
    ok: bool
    missing: list[RequiredChannel]
    trial_used: int = 0
    trial_remaining: int = 0
    trial_mode: bool = False


async def list_channels(session: AsyncSession) -> list[RequiredChannel]:
    rows = (await session.execute(select(RequiredChannel).order_by(RequiredChannel.id))).scalars().all()
    return list(rows)


async def add_channel(
    session: AsyncSession, chat_id: int, title: str = "", invite_link: str = ""
) -> RequiredChannel:
    existing = await session.scalar(select(RequiredChannel).where(RequiredChannel.chat_id == chat_id))
    if existing:
        if title:
            existing.title = title
        if invite_link:
            existing.invite_link = invite_link
        await session.flush()
        return existing
    row = RequiredChannel(chat_id=chat_id, title=title or str(chat_id), invite_link=invite_link)
    session.add(row)
    await session.flush()
    return row


async def del_channel(session: AsyncSession, chat_id: int) -> bool:
    row = await session.scalar(select(RequiredChannel).where(RequiredChannel.chat_id == chat_id))
    if not row:
        return False
    await session.delete(row)
    return True


async def user_is_member(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
    except TelegramError:
        return False
    return member.status in {"creator", "administrator", "member", "restricted"}


async def count_successful_generations(session: AsyncSession, telegram_id: int) -> int:
    n = await session.scalar(
        select(func.count())
        .select_from(Generation)
        .where(
            Generation.telegram_id == telegram_id,
            Generation.status == GenerationStatus.SUCCESS,
        )
    )
    return int(n or 0)


async def check_subscriptions(
    bot: Bot,
    session: AsyncSession,
    user_id: int,
    *,
    trial_limit: int = FREE_TRIAL_GENERATIONS,
) -> ChannelCheckResult:
    channels = await list_channels(session)
    if not channels:
        return ChannelCheckResult(ok=True, missing=[])

    missing: list[RequiredChannel] = []
    for ch in channels:
        if not await user_is_member(bot, ch.chat_id, user_id):
            missing.append(ch)

    if not missing:
        return ChannelCheckResult(ok=True, missing=[])

    used = await count_successful_generations(session, user_id)
    remaining = max(0, trial_limit - used)
    if used < trial_limit:
        return ChannelCheckResult(
            ok=True,
            missing=missing,
            trial_used=used,
            trial_remaining=remaining,
            trial_mode=True,
        )
    return ChannelCheckResult(
        ok=False,
        missing=missing,
        trial_used=used,
        trial_remaining=0,
        trial_mode=False,
    )


DEFAULT_CHANNEL_JOIN = (
    "Pour générer un fichier, rejoins d'abord ces canaux.\n"
    "C'est gratuit. Aucun paiement, aucun abonnement payant.\n"
    "Inscris-toi, puis reviens ici et relance.\n\n"
    "{channels}"
)


def _channels_block(missing: list[RequiredChannel]) -> str:
    lines = []
    for ch in missing:
        name = ch.title or str(ch.chat_id)
        if ch.invite_link:
            lines.append(f"• {name}\n  {ch.invite_link}")
        else:
            lines.append(f"• {name}")
    return "\n".join(lines)


def format_missing_message(missing: list[RequiredChannel]) -> str:
    return DEFAULT_CHANNEL_JOIN.replace("{channels}", _channels_block(missing))


async def format_join_message(session: AsyncSession, missing: list[RequiredChannel]) -> str:
    block = _channels_block(missing)
    tpl = (await get_setting(session, "channel_join_msg") or "").strip()
    if not tpl:
        tpl = DEFAULT_CHANNEL_JOIN
    if "{channels}" in tpl:
        return tpl.replace("{channels}", block)
    return f"{tpl}\n\n{block}"


def format_trial_nudge(check: ChannelCheckResult) -> str:
    left = max(0, check.trial_remaining - 1)
    if left <= 0:
        return (
            "ℹ️ Tu viens d'utiliser ta dernière génération libre.\n"
            "Pour continuer à utiliser le bot, rejoins notre canal officiel."
        )
    return (
        f"ℹ️ Pour l'instant, rejoindre notre canal officiel est facultatif "
        f"(il te reste {left} génération(s) libre(s)), "
        f"mais cela deviendra obligatoire dans {left} génération(s) "
        f"pour continuer à utiliser le bot."
    )


def channel_join_keyboard(missing: list[RequiredChannel]) -> InlineKeyboardMarkup | None:
    buttons = []
    for ch in missing:
        if ch.invite_link:
            label = f"📢 Rejoindre {ch.title}" if ch.title else "📢 Rejoindre le Canal Officiel"
            buttons.append([InlineKeyboardButton(label, url=ch.invite_link)])
    if not buttons:
        return None
    return InlineKeyboardMarkup(buttons)
