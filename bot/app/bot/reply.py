from __future__ import annotations

import re

from telegram import Message, ReplyKeyboardMarkup
from telegram.error import BadRequest

from app.bot.orange import merge_reply_markup, orange_keyboard
from app.bot.orange2_button import orange2_button_markup
from app.services.bot_settings import get_setting

MESS_SEPARATOR = (
    "\n\n\n\n"
    "=============================================================\n"
    "{body}\n"
    "============================================================="
)

# Telegram Bot API n'accepte que ces balises HTML (PAS <font color>).
_FONT_TAG = re.compile(r"</?font\b[^>]*>", re.IGNORECASE)
_MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
_MD_BOLD = re.compile(r"\*\*(.+?)\*\*")
_MD_STRIKE = re.compile(r"~~(.+?)~~")
_MD_SPOILER = re.compile(r"\|\|(.+?)\|\|")
_MD_CODE = re.compile(r"`([^`]+)`")
_MD_ITALIC_STAR = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
_MD_ITALIC_UNDER = re.compile(r"(?<!_)__(?!_)(.+?)(?<!_)__(?!_)")


def to_telegram_html(text: str) -> str:
    """Convertit Markdown 'app Telegram' + nettoie le HTML non supporté."""
    if not text:
        return ""
    out = _FONT_TAG.sub("", text)
    out = _MD_LINK.sub(r'<a href="\2">\1</a>', out)
    out = _MD_BOLD.sub(r"<b>\1</b>", out)
    out = _MD_STRIKE.sub(r"<s>\1</s>", out)
    out = _MD_SPOILER.sub(r"<tg-spoiler>\1</tg-spoiler>", out)
    out = _MD_CODE.sub(r"<code>\1</code>", out)
    out = _MD_ITALIC_STAR.sub(r"<i>\1</i>", out)
    out = _MD_ITALIC_UNDER.sub(r"<i>\1</i>", out)
    return out


def strip_markup(text: str) -> str:
    return re.sub(r"<[^>]+>", "", to_telegram_html(text))


async def brand_suffix(session) -> str:
    body = (await get_setting(session, "mess") or "").strip()
    if not body:
        return ""
    return MESS_SEPARATOR.format(body=to_telegram_html(body))


def _attach_orange_keyboard(kwargs: dict, extra=None) -> None:
    """Ajoute le bouton Orange (et Orange 2 si présent) SANS écraser un ReplyKeyboardMarkup."""
    existing = kwargs.get("reply_markup")
    # ReplyKeyboard (boutons bas d'écran) : on ne touche pas — Telegram n'accepte qu'un seul type
    if isinstance(existing, ReplyKeyboardMarkup):
        return
    if existing is not None and getattr(existing, "keyboard", None) is not None:
        return
    kb = orange_keyboard()
    if extra is not None:
        kb = merge_reply_markup(extra, kb)
    if existing is not None and getattr(existing, "inline_keyboard", None) is not None:
        kwargs["reply_markup"] = merge_reply_markup(existing, kb)
    else:
        kwargs["reply_markup"] = kb


async def send_text(message: Message, text: str, *, session_factory, html: bool = True, **kwargs):
    """Envoie toujours en HTML Telegram (gras/italique/liens). Repli texte brut si parse échoue."""
    suffix, o2 = "", None
    try:
        async with session_factory() as session:
            suffix = await brand_suffix(session)
            o2 = await orange2_button_markup(session)
    except Exception:
        suffix = ""
        o2 = None

    _attach_orange_keyboard(kwargs, o2)

    full = to_telegram_html(text or "") + suffix
    try:
        return await message.reply_html(full, **kwargs)
    except BadRequest:
        return await message.reply_text(strip_markup(full), **kwargs)
