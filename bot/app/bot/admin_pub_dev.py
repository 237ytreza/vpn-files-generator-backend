"""
Commandes admin liées à l'intro de publication et au guide DEV.

  /setpubintro   — message avant publication auto (bot_settings.schedule_intro)
  /setdevguide   — guide markdown envoyé aux nouveaux DEV (bot_settings.dev_guide)

Ne PAS importer is_admin depuis admin.py ici (import circulaire).
"""
from __future__ import annotations

import logging
from io import BytesIO

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.schedule_ui import DEFAULT_PUB_INTRO, load_default_dev_guide
from app.services.bot_settings import get_setting, set_setting

log = logging.getLogger(__name__)


def _is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Vérif admin locale — évite d'importer app.bot.admin (cycle)."""
    return bool(
        update.effective_user
        and update.effective_user.id in context.application.bot_data["settings"].admin_id_set
    )


async def setpubintro(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.")
        return
    replied = update.effective_message.reply_to_message
    value = " ".join(context.args or []).strip()
    if replied and (replied.text or replied.caption) and not value:
        value = (replied.text or replied.caption or "").strip()
    sf = context.application.bot_data["session_factory"]
    if not value and not (replied and (replied.text or replied.caption)):
        async with sf() as session:
            current = await get_setting(session, "schedule_intro")
        await update.effective_message.reply_text(
            "Usage : /setpubintro <texte>\n"
            "ou réponds à un message avec /setpubintro\n"
            "/setpubintro -  → texte par défaut\n\n"
            f"Actuel :\n{current or DEFAULT_PUB_INTRO}"
        )
        return
    if value == "-":
        value = ""
    async with sf() as session:
        await set_setting(session, "schedule_intro", value)
        await session.commit()
    await update.effective_message.reply_text("Message de présentation (pub auto) enregistré.")


async def setdevguide(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.")
        return
    replied = update.effective_message.reply_to_message
    value = " ".join(context.args or []).strip()
    sf = context.application.bot_data["session_factory"]

    # Réponse à un document .md / .txt
    if replied and replied.document and not value:
        doc = replied.document
        name = (doc.file_name or "").lower()
        if name.endswith((".md", ".txt", ".markdown")) or (doc.mime_type or "").startswith("text/"):
            try:
                tg_file = await context.bot.get_file(doc.file_id)
                data = await tg_file.download_as_bytearray()
                value = bytes(data).decode("utf-8", errors="replace")
            except Exception as exc:
                await update.effective_message.reply_text(f"Impossible de lire le fichier : {exc}")
                return
        else:
            await update.effective_message.reply_text("Réponds à un fichier .md ou .txt")
            return
    elif replied and (replied.text or replied.caption) and not value:
        value = (replied.text or replied.caption or "").strip()

    if not value:
        async with sf() as session:
            current = await get_setting(session, "dev_guide")
        preview = (current or load_default_dev_guide())[:800]
        await update.effective_message.reply_text(
            "Usage :\n"
            "• réponds à un message long avec /setdevguide\n"
            "• ou réponds à un fichier .md / .txt avec /setdevguide\n"
            "• /setdevguide -  → guide par défaut (fichier guides/GUIDE_DEV.md)\n\n"
            f"Aperçu actuel :\n{preview}…"
        )
        return
    if value == "-":
        value = ""
    async with sf() as session:
        await set_setting(session, "dev_guide", value)
        await session.commit()
    await update.effective_message.reply_text(
        f"Guide DEV enregistré ({len(value)} caractères)." if value else "Guide DEV remis au défaut."
    )


async def notify_new_dev(bot, session_factory, tid: int) -> bool:
    """Envoie en privé l'annonce + le guide .md. False si le user n'a pas /start le bot."""
    async with session_factory() as session:
        guide = (await get_setting(session, "dev_guide") or "").strip()
    if not guide:
        guide = load_default_dev_guide()
    try:
        await bot.send_message(
            tid,
            "Ton compte développeur est actif.\n\n"
            "Ouvre une discussion privée avec moi et envoie /dev.\n"
            "Le guide de configuration est en pièce jointe.\n\n"
            "Aide rapide : /helpdev /helppayload /helpsni /helpssh /helpcongmess",
        )
        bio = BytesIO(guide.encode("utf-8"))
        bio.name = "GUIDE_DEV.md"
        await bot.send_document(
            chat_id=tid,
            document=bio,
            filename="GUIDE_DEV.md",
            caption="Guide compte développeur — lis-le puis envoie /dev",
        )
        return True
    except Exception:
        log.exception("notify_new_dev tid=%s", tid)
        return False
