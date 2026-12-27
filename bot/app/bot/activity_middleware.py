"""Enregistre chaque update Telegram (commandes, textes, callbacks)."""
from __future__ import annotations

import logging
from typing import Any

from telegram import Update
from telegram.ext import ContextTypes

from app.services.activity_log import log_from_update

log = logging.getLogger(__name__)


def _details_from_update(update: Update) -> tuple[str, dict[str, Any]]:
    details: dict[str, Any] = {}
    action = "update"

    if update.message:
        msg = update.message
        text = (msg.text or msg.caption or "")[:500]
        if text.startswith("/"):
            action = "command"
            details["command"] = text.split()[0].split("@")[0].lower()
            details["args"] = text[len(details["command"]) :].strip()[:300]
        else:
            action = "message_text"
            details["text"] = text
        details["chat_id"] = msg.chat_id
        details["message_id"] = msg.message_id
    elif update.callback_query:
        cq = update.callback_query
        action = "callback"
        details["data"] = (cq.data or "")[:300]
        if cq.message:
            details["chat_id"] = cq.message.chat_id
    elif update.edited_message:
        action = "edited_message"
        details["text"] = (update.edited_message.text or "")[:300]
    else:
        action = type(update).name if hasattr(type(update), "name") else "other"

    return action, details


async def activity_log_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """À enregistrer en group=-1 pour capturer tout avant les autres handlers."""
    if not update or not update.effective_user:
        return
    try:
        action, details = _details_from_update(update)
        # enrichit avec état conversation si présent
        if context.user_data:
            safe_state = {
                k: v
                for k, v in context.user_data.items()
                if k in ("vpn_type", "country", "network", "step", "wizard")
            }
            if safe_state:
                details["state"] = safe_state
        sf = context.application.bot_data.get("session_factory")
        if sf:
            await log_from_update(sf, update, action, details)
    except Exception:
        log.exception("activity_log_handler")
