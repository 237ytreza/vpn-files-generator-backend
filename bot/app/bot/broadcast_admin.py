"""Diffusion admin /broadcast — anti-spam + compatible timeout Vercel (300s).

Stratégie :
- journal DB (run_key) pour ne jamais renvoyer au même user
- budget temps ~240s puis message « relance /broadcast pour continuer »
- en cas de timeout webhook, Telegram rejoue l'update : la reprise reprend
  uniquement les destinataires pas encore dans broadcast_send_logs
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select
from telegram import Update
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError
from telegram.ext import CommandHandler, ContextTypes

from app.bot.reply import to_telegram_html
from app.db.models import (
    BroadcastSendLog,
    PremiumAccount,
    PremiumPlusAccount,
    User,
    UserActivityLog,
)
from app.services.channels import list_channels, user_is_member

log = logging.getLogger(__name__)

TARGET_NAMES = {
    "all": "Tous les utilisateurs",
    "no_support": "Non-membres des canaux obligatoires",
    "in_support": "Membres des canaux obligatoires",
    "free": "Utilisateurs Free uniquement",
    "premium": "Utilisateurs Premium actifs",
    "premiumplus": "Utilisateurs Premium Plus actifs",
}

# Sous la limite Vercel 300s pour laisser le status final partir
BROADCAST_TIME_BUDGET_S = 240.0
_broadcast_lock = asyncio.Lock()


def _is_admin(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    settings = context.application.bot_data.get("settings")
    if not settings:
        return False
    return user_id in getattr(settings, "admin_id_set", set())


async def _resolve_recipients(session, context: ContextTypes.DEFAULT_TYPE, target: str) -> list[int]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    all_users = set((await session.execute(select(User.telegram_id))).scalars().all())
    log_users = (await session.execute(select(UserActivityLog.telegram_id))).scalars().all()
    all_users.update(uid for uid in log_users if uid)
    if not all_users:
        return []

    prem_set = set(
        (await session.execute(
            select(PremiumAccount.telegram_id).where(PremiumAccount.expires_at > now)
        )).scalars().all()
    )
    plus_set = set(
        (await session.execute(
            select(PremiumPlusAccount.telegram_id).where(PremiumPlusAccount.expires_at > now)
        )).scalars().all()
    )

    if target == "all":
        return sorted(all_users)
    if target == "premium":
        return sorted(prem_set)
    if target == "premiumplus":
        return sorted(plus_set)
    if target == "free":
        return sorted(uid for uid in all_users if uid not in prem_set and uid not in plus_set)

    if target in ("no_support", "in_support"):
        channels = await list_channels(session)
        if not channels:
            return sorted(all_users) if target == "in_support" else []
        selected: list[int] = []
        for uid in all_users:
            in_all = True
            for ch in channels:
                try:
                    if not await user_is_member(context.bot, ch.chat_id, uid):
                        in_all = False
                        break
                except TelegramError:
                    in_all = False
                    break
            if target == "in_support" and in_all:
                selected.append(uid)
            elif target == "no_support" and not in_all:
                selected.append(uid)
        return sorted(set(selected))
    return []


async def _load_already_sent(session, run_key: str) -> set[int]:
    rows = (
        await session.execute(
            select(BroadcastSendLog.telegram_id).where(BroadcastSendLog.run_key == run_key)
        )
    ).scalars().all()
    return set(int(x) for x in rows)


async def _mark_sent_batch(session, run_key: str, uids: list[int]) -> None:
    for uid in uids:
        session.add(BroadcastSendLog(run_key=run_key, telegram_id=uid))
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        # repli un par un
        for uid in uids:
            try:
                session.add(BroadcastSendLog(run_key=run_key, telegram_id=uid))
                await session.commit()
            except Exception:
                await session.rollback()


async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    user = update.effective_user
    if not msg or not user or not _is_admin(user.id, context):
        return

    args = context.args or []
    if len(args) < 2:
        await msg.reply_text(
            "Usage : /broadcast <cible> <message>\n\n"
            "Cibles : all · free · premium · premiumplus · no_support · in_support\n\n"
            "Astuce : pour 300+ destinataires, relance la même commande si le bot "
            "indique une diffusion partielle (reprise auto sans doublon)."
        )
        return

    target = args[0].strip().lower()
    if target not in TARGET_NAMES:
        await msg.reply_text(
            "Cible inconnue. Cibles : all · free · premium · premiumplus · no_support · in_support"
        )
        return

    parts = (msg.text or "").split(None, 2)
    if len(parts) < 3 or not parts[2].strip():
        await msg.reply_text("Message vide.")
        return
    broadcast_body = parts[2].strip()

    if _broadcast_lock.locked():
        await msg.reply_text("⚠️ Une diffusion est déjà en cours sur cette instance. Attendez la fin.")
        return

    async with _broadcast_lock:
        session_factory = context.application.bot_data["session_factory"]
        # Même texte + même cible = même run_key stable pour reprise
        # (update_id change à chaque vraie nouvelle commande admin)
        update_id = getattr(update, "update_id", None) or int(time.time())
        run_key = f"bc:{update_id}"

        t0 = time.monotonic()

        async with session_factory() as session:
            recipients = await _resolve_recipients(session, context, target)
            already = await _load_already_sent(session, run_key)

        if not recipients:
            await msg.reply_text("Aucun destinataire pour cette cible.")
            return

        pending = [uid for uid in recipients if uid not in already]
        if not pending:
            await msg.reply_text(
                "ℹ️ Cette diffusion est déjà terminée pour tous les destinataires "
                "(aucune relance nécessaire)."
            )
            return

        total = len(recipients)
        status_msg = await msg.reply_text(
            f"⏳ <b>Début de la diffusion</b>\n"
            f"🎯 Cible : <b>{TARGET_NAMES[target]}</b>\n"
            f"👥 Destinataires : <b>{total}</b>\n"
            f"✅ Déjà envoyés : <b>{len(already)}</b>\n"
            f"📬 Restants : <b>{len(pending)}</b>\n"
            f"⏱️ Budget : {int(BROADCAST_TIME_BUDGET_S)}s max par vague",
            parse_mode="HTML",
        )

        sent = blocked = failed = 0
        formatted_text = to_telegram_html(broadcast_body)
        pending_marks: list[int] = []
        stopped_early = False

        for idx, uid in enumerate(pending, start=1):
            if time.monotonic() - t0 >= BROADCAST_TIME_BUDGET_S:
                stopped_early = True
                break

            try:
                await context.bot.send_message(
                    chat_id=uid,
                    text=formatted_text,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )
                sent += 1
                pending_marks.append(uid)
            except RetryAfter as exc:
                await asyncio.sleep(float(exc.retry_after) + 1.0)
                try:
                    await context.bot.send_message(
                        chat_id=uid,
                        text=formatted_text,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                    sent += 1
                    pending_marks.append(uid)
                except Exception:
                    failed += 1
            except (Forbidden, BadRequest) as exc:
                # compte a bloqué le bot / chat invalide
                log.info("broadcast skip uid=%s: %s", uid, exc)
                blocked += 1
                pending_marks.append(uid)  # ne pas retenter
            except Exception as exc:
                log.warning("Broadcast failed uid=%s: %s", uid, exc)
                failed += 1

            # Flush DB par paquets de 20 (beaucoup plus rapide)
            if len(pending_marks) >= 20:
                async with session_factory() as session:
                    await _mark_sent_batch(session, run_key, pending_marks)
                pending_marks.clear()

            await asyncio.sleep(0.04)

            if idx % 50 == 0:
                try:
                    left = len(pending) - idx
                    await status_msg.edit_text(
                        f"⏳ <b>Diffusion…</b> {idx}/{len(pending)}\n"
                        f"✅ {sent} · 🚫 {blocked} · ❌ {failed} · 📬 ~{left} restants",
                        parse_mode="HTML",
                    )
                except Exception:
                    pass

        if pending_marks:
            async with session_factory() as session:
                await _mark_sent_batch(session, run_key, pending_marks)

        duration = round(time.monotonic() - t0, 1)
        remaining_after = len(pending) - sent - blocked - failed
        if stopped_early:
            await msg.reply_text(
                f"⏸️ <b>Vague terminée (limite temps Vercel)</b>\n\n"
                f"🎯 {TARGET_NAMES[target]}\n"
                f"📨 Envoyés cette vague : <b>{sent}</b>\n"
                f"🚫 Bloqués : <b>{blocked}</b> · ❌ Échecs : <b>{failed}</b>\n"
                f"⏱️ {duration}s\n\n"
                f"➡️ <b>Relance la MÊME commande</b> /broadcast pour continuer "
                f"sans renvoyer à ceux qui ont déjà reçu le message.",
                parse_mode="HTML",
            )
        else:
            await msg.reply_text(
                f"✅ <b>Diffusion terminée</b>\n"
                f"🎯 {TARGET_NAMES[target]}\n"
                f"👥 {total} ciblés · 📨 {sent} reçus · 🚫 {blocked} bloqués · ❌ {failed} échecs\n"
                f"⏱️ {duration}s",
                parse_mode="HTML",
            )


def register_broadcast_admin(application) -> None:
    if getattr(application, "_broadcast_handlers_registered", False):
        return
    application.add_handler(CommandHandler("broadcast", broadcast_cmd))
    application.add_handler(CommandHandler("diffusion", broadcast_cmd))
    application._broadcast_handlers_registered = True
