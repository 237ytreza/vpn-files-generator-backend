"""
Message d'intro avant publication automatique + boutons.
Clé bot_settings : schedule_intro
Commande admin : /setpubintro
"""
from __future__ import annotations

import logging
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from app.services.bot_settings import get_setting

log = logging.getLogger(__name__)

DEFAULT_PUB_INTRO = (
    "Salut, je suis t.me/vpn_files_generator_bot\n"
    "un bot développé par @vpn_files_generator pour automatiser "
    "la génération et la distribution de fichiers VPN.\n"
    "Je publierai régulièrement des fichiers dans ce groupe."
)

BOT_URL = "https://t.me/vpn_files_generator_bot"
DEV_URL = "https://t.me/vpn_files_generator"
SUPPORT_URL = "https://t.me/vpn_files_generator_support"


def intro_keyboard() -> InlineKeyboardMarkup:
    """Bouton bot en surbrillance (style primary) + dev + support."""
    try:
        bot_btn = InlineKeyboardButton(
            "⚡ GÉNÉRER MON FICHIER",
            url=BOT_URL,
            style="primary",
        )
    except TypeError:
        # python-telegram-bot trop ancien pour style=
        bot_btn = InlineKeyboardButton("⚡ GÉNÉRER MON FICHIER", url=BOT_URL)
    return InlineKeyboardMarkup(
        [
            [bot_btn],
            [
                InlineKeyboardButton("👨‍💻 Développeur", url=DEV_URL),
                InlineKeyboardButton("🛟 Support", url=SUPPORT_URL),
            ],
        ]
    )


async def resolve_intro_text(session) -> str:
    text = (await get_setting(session, "schedule_intro") or "").strip()
    if not text or text == "-":
        return DEFAULT_PUB_INTRO
    return text


async def send_publication_intro(bot, chat_id: int, session) -> None:
    """Envoie le message de présentation + boutons avant les fichiers."""
    intro = await resolve_intro_text(session)
    # to_telegram_html si dispo
    try:
        from app.bot.reply import to_telegram_html

        body = to_telegram_html(intro)
        parse_mode = "HTML"
    except Exception:
        body = intro
        parse_mode = None
    try:
        await bot.send_message(
            chat_id=chat_id,
            text=body,
            parse_mode=parse_mode,
            reply_markup=intro_keyboard(),
            disable_web_page_preview=True,
        )
    except Exception:
        log.exception("send_publication_intro chat_id=%s", chat_id)


def load_default_dev_guide() -> str:
    """Charge guides/GUIDE_DEV.md si présent, sinon un texte court."""
    candidates = [
        Path(__file__).resolve().parents[2] / "guides" / "GUIDE_DEV.md",
        Path("guides/GUIDE_DEV.md"),
        Path("GUIDE_DEV.md"),
    ]
    for p in candidates:
        if p.is_file():
            try:
                return p.read_text(encoding="utf-8")
            except Exception:
                pass
    return (
        "# Guide compte Développeur\n\n"
        "Ton compte DEV est actif.\n"
        "En privé avec le bot, envoie /dev puis configure :\n"
        "- /addpayload /addsni /addssh /setcongmess\n"
        "- Test : /gen\n"
        "Aide : /helpdev\n"
    )
