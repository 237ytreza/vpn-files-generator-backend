"""Bouton Orange 2 mis en évidence. Module volontairement léger : reply.py peut l'importer sans cycle."""
from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from app.services.bot_settings import get_setting
from app.services.orange2_core import CB_MENU
from app.services.orange2_policy import SETTINGS


def orange2_keyboard(button_text: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(button_text, callback_data=CB_MENU)]])


async def orange2_button_markup(session) -> InlineKeyboardMarkup:
    """Texte réglable avec /set-orange2-button-text ; valeur par défaut de la politique sinon."""
    text = (await get_setting(session, 'orange2_button_text') or '').strip() or SETTINGS['button_text'].default
    return orange2_keyboard(text[:64])
