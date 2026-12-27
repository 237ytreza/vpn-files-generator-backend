"""Partage viral 1-clic après génération gratuite.

Contrainte anti-modération : aucun lien http/https/t.me et aucun @ dans le texte partagé.
"""
from __future__ import annotations

from urllib.parse import quote

VIRAL_SHARE_TEXT = (
    "Je viens de découvrir un bot telegram qui offre des fichiers orange illimité de 4 jours Gratuits\n"
    "\n"
    "Comment y accéder : \n"
    "va dans la barre de recherche telegram et tape vpn_files_generator_bot \n"
    "choisi le premier résultat\n"
    "démarre le robot et génère ton fichier."
)

VIRAL_CTA = (
    "🚀 Partage ce bot avec tes amis pour débloquer plus d'avantages Premium !\n"
    "Un clic suffit :"
)


def assert_share_text_safe(text: str = VIRAL_SHARE_TEXT) -> None:
    lowered = text.lower()
    for token in ("http://", "https://", "t.me/", "telegram.me"):
        if token in lowered:
            raise ValueError(f"texte de partage interdit: contient {token!r}")
    if "@" in text:
        raise ValueError("texte de partage interdit: contient @")


def share_url(text: str = VIRAL_SHARE_TEXT) -> str:
    assert_share_text_safe(text)
    return f"https://t.me/share/url?text={quote(text)}"


def share_keyboard(text: str = VIRAL_SHARE_TEXT):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("📤 Partager le bot (1 clic)", url=share_url(text))]]
    )
