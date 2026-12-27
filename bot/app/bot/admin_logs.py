"""Commandes admin : /logs <telegram_id> et /logs_recent"""
from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.services.activity_log import fetch_recent_logs, fetch_user_logs, format_log_line


def _is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    return bool(
        update.effective_user
        and update.effective_user.id in context.application.bot_data["settings"].admin_id_set
    )


async def logs_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update, context):
        return
    args = context.args or []
    if not args or not args[0].lstrip("-").isdigit():
        await update.effective_message.reply_text(
            "Usage : /logs <telegram_id> [limit]\nExemple : /logs 123456789 30"
        )
        return
    tid = int(args[0])
    limit = int(args[1]) if len(args) > 1 and args[1].isdigit() else 40
    limit = max(1, min(limit, 100))
    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        rows = await fetch_user_logs(session, tid, limit=limit)
    if not rows:
        await update.effective_message.reply_text(f"Aucun log pour {tid}.")
        return
    lines = [f"📋 Logs user {tid} (récent → ancien, max {limit})"]
    for r in rows:
        lines.append(format_log_line(r))
    text = "\n".join(lines)
    # découpe
    while text:
        await update.effective_message.reply_text(text[:3500])
        text = text[3500:]


async def logs_recent_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update, context):
        return
    args = context.args or []
    limit = int(args[0]) if args and args[0].isdigit() else 40
    limit = max(1, min(limit, 100))
    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        rows = await fetch_recent_logs(session, limit=limit)
    if not rows:
        await update.effective_message.reply_text("Aucun log récent.")
        return
    lines = [f"📋 Logs récents (max {limit})"]
    for r in rows:
        un = f"@{r.username}" if r.username else ""
        lines.append(f"{r.telegram_id} {un} | {format_log_line(r)}")
    text = "\n".join(lines)
    while text:
        await update.effective_message.reply_text(text[:3500])
        text = text[3500:]
