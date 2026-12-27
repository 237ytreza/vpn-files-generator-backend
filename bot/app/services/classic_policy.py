"""Règles des fichiers classiques (/gen) : quotas hebdomadaires, durées par
formule et message promotionnel des fichiers gratuits.

Module pur (aucun accès base / Telegram) pour être testé facilement.
"""
from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone

PLAN_FREE, PLAN_PREMIUM, PLAN_PLUS = "free", "premium", "premiumplus"
WINDOW_DAYS = 7  # quota glissant sur 7 jours

# Clés de réglages (nouvelles clés => les anciens réglages par jour ne s'appliquent plus)
QUOTA_KEYS = {PLAN_FREE: "classic_quota_free", PLAN_PREMIUM: "classic_quota_premium", PLAN_PLUS: "classic_quota_premiumplus"}
DAYS_KEYS = {PLAN_FREE: "classic_days_free", PLAN_PREMIUM: "classic_days_premium", PLAN_PLUS: "classic_days_premiumplus"}

DEFAULTS = {
    "classic_quota_free": "3",            # 3 fichiers / semaine
    "classic_quota_premium": "7",         # 7 fichiers / semaine
    "classic_quota_premiumplus": "unlimited",
    "classic_days_free": "1",             # 24 h
    "classic_days_premium": "2",          # 48 h
    "classic_days_premiumplus": "3",      # repli si l'expiration du compte serveur est inconnue
    "classic_plus_max_hours": "95",       # Premium Plus : plafond strictement < 4 jours
    "free_watermark_enabled": "1",
    "free_watermark": "",                 # vide = texte par défaut ci-dessous
}

# Formats dont le message par défaut ne doit JAMAIS être modifié.
WATERMARK_EXCLUDED = {"socksip"}


def parse_quota(raw: str | None, default: str) -> int | None:
    """None = illimité."""
    value = (raw if raw not in (None, "") else default).strip().lower()
    if value in {"unlimited", "illimite", "illimité", "-1"}:
        return None
    try:
        return max(0, int(value))
    except ValueError:
        return parse_quota(default, "unlimited") if raw is not None and raw != default else None


def parse_days(raw: str | None, default: str) -> int:
    try:
        return max(0, int((raw if raw not in (None, "") else default).strip()))
    except ValueError:
        return int(default)


def quota_allows(used_in_window: int, limit: int | None) -> bool:
    return limit is None or used_in_window < limit


def bot_link(bot_username: str | None) -> str:
    name = (bot_username or "").lstrip("@").strip()
    return f"https://t.me/{name}" if name else "https://t.me/"


DEFAULT_WATERMARK = (
    '<font color="#FF6F00"><b>⚠️ FICHIER GRATUIT – VALABLE 24 H SEULEMENT</b></font><br>'
    '<font color="#9E9E9E">Ce fichier a peut-être été partagé par un ami. Il va bientôt s\'arrêter.</font><br><br>'
    '<font color="#00B0FF"><b>🤖 C\'EST QUOI LE BOT ?</b></font><br>'
    '<font color="#FFFFFF">Un robot Telegram qui crée pour toi un fichier internet personnel, '
    'en 1 clic, 24 h/24 et 7 j/7. Rien à configurer : tu choisis ton pays, ton réseau, '
    'et tu reçois ton fichier prêt à importer.</font><br><br>'
    '<font color="#00E676"><b>👉 CRÉE TON PROPRE FICHIER GRATUITEMENT :</b></font><br>'
    '<a href="{bot_link}"><font color="#00E676"><b>{bot_link}</b></font></a><br><br>'
    '<font color="#FFD600"><b>⭐ AVEC PREMIUM, TU DÉBLOQUES :</b></font><br>'
    '<font color="#FFFFFF">• Serveurs ultra-rapides jusqu\'à 10 Gbps<br>'
    '• Fichiers de 48 h au lieu de 24 h<br>'
    '• Connexion stable, sans coupure<br>'
    '• Orange illimité 4 jours<br>'
    '• Premium Plus : quota illimité MTN, Orange et Camtel</font><br><br>'
    '<font color="#FFD600"><b>💰 Dès 350 FCFA / semaine</b></font><br>'
    '<font color="#FFFFFF">Ouvre le bot, tape /premium ou contacte {admin}</font>'
)


def build_watermark(template: str | None, *, bot_username: str | None, admin_contact: str) -> str:
    text = (template or "").strip() or DEFAULT_WATERMARK
    data = {"bot_link": html.escape(bot_link(bot_username), quote=True), "admin": html.escape(admin_contact)}
    try:
        return text.format(**data)
    except (KeyError, IndexError, ValueError):
        return text


def apply_watermark(vpn_type: str, plan: str, original: str, watermark: str, enabled: bool = True) -> str:
    """Message final du fichier. Seuls les fichiers gratuits sont marqués, jamais SocksIP."""
    if not enabled or plan != PLAN_FREE or vpn_type in WATERMARK_EXCLUDED or not watermark:
        return original
    return watermark


def plus_expiry(now: datetime, account_expires_at: datetime | None, max_hours: int, fallback_days: int) -> int:
    """Premium Plus : expire avec le compte serveur, sans jamais atteindre 4 jours."""
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    max_hours = max(1, min(int(max_hours), 95))
    cap = now + timedelta(hours=max_hours)
    if account_expires_at is None:
        end = now + timedelta(days=max(1, fallback_days))
    else:
        end = account_expires_at if account_expires_at.tzinfo else account_expires_at.replace(tzinfo=timezone.utc)
    end = min(end, cap)
    if end <= now:
        end = now + timedelta(hours=1)
    return int(end.timestamp())
