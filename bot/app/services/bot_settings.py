from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BotSetting

DEFAULTS = {


    "orange_server_select_msg": (
        "{count} serveurs disponibles. Veuillez en sélectionner un.\n\n"
        "Note : si le fichier généré ne fonctionne pas correctement, "
        "veuillez en régénérer un autre en sélectionnant un nouveau serveur."
    ),
    "orange_server_prefix": "Srv-",
    "orange_renewal_broadcast_msg": (
        "🍊 Nouveaux serveurs Orange disponibles !\n\n"
        "Le renouvellement a réussi : {count} nouveau(x) serveur(s).\n"
        "Ouvrez le bot et sélectionnez ORANGE ILLIMITE RAPIDE "
        "pour générer de nouveaux fichiers."
    ),
    "last_orange_broadcast_at": "",
    # ... conservez les clés existantes ("description", etc.) ...


    
    "description": "Bot de génération de fichiers VPN.",
    "contacts": "",
    "links": "",
    # Pied de page chat (/mess) et message embarqué dans les configs (/filemess)
    "mess": "",
    "file_message": "",
    # Quotas (personnalisables admin)
    "quota_free": "1",
    "quota_premium": "10",
    "days_free": "2",
    "days_premium": "4",
    # Textes conversion / UX
    "premium_page": (
        "⭐ <b>Offre Premium</b>\n\n"
        "• {quota_premium} fichiers / semaine (Premium Plus : illimité)\n"
        "• Fichiers valables {days_premium} jours\n"
        "• Payloads haut débit (≥ 200 Mo ou illimité)\n"
        "• Serveurs SSH <b>Europe</b> (meilleure route Cameroun)\n\n"
        "Paliers : 7 jours · 30 jours · 90 jours\n"
        "Pour activer : contactez l'administrateur.\n"
        "{contacts}"
    ),
    "premium_invite": (
        "💡 Passez en <b>Premium</b> : {quota_premium} fichiers/semaine, fichiers de {days_premium} j, "
        "SSH Europe, meilleurs payloads.\n→ /premium"
    ),
    "premium_block": (
        "⛔ Quota gratuit atteint ({quota_free} fichiers / semaine).\n\n"
        "⭐ Premium : {quota_premium} fichiers/semaine · fichiers de {days_premium} j · serveurs 10 Gbps\n👑 Premium Plus : illimité · durée maximale\n"
        "→ /premium"
    ),
    "premium_nudge": (
        "⭐ Passez en <b>Premium</b> pour plus de générations, configs plus longues,\n"
        "SSH Europe et meilleurs payloads.\n"
        "→ /premium"
    ),
    "premium_nudge_per_week": "3",
    # Parrainage (valeurs par défaut, modifiables via /setreferral)
    "ref_batch_size": "5",
    "ref_batch_days": "3",
    "ref_premium_batch_size": "5",
    "ref_premium_batch_days": "3",
    "ref_referee_days": "3",
    "ref_monthly_cap_days": "20",
    "ref_share_text": (
        "Génère tes configs VPN en 3 clics avec ce bot : {link}"
    ),
    "premium_remind": (
        "⏰ Votre Premium expire bientôt.\n"
        "Contactez l'admin pour renouveler, sinon retour au compte standard "
        "({quota_free} fichiers/semaine, fichiers de {days_free} j)."
    ),
    # Quotas Orange (7 jours glissants) — modifiables /setorangequota
    "orange_quota_free": "1",
    "orange_quota_premium": "3",
    "orange_quota_premiumplus": "21",
    "orange_msg_remaining": (
        "🍊 Orange — reste {remaining}/{limit} (7 derniers jours).\n"
        "⭐ Envie de plus ? Passe au plan supérieur → /premium"
    ),
    "orange_msg_block_free": (
        "⛔ Quota Orange gratuit atteint ({used}/{limit} sur 7 jours).\n\n"
        "⭐ Premium : plus de fichiers Orange, configs prioritaires.\n"
        "Contacte l'admin ou → /premium"
    ),
    "orange_msg_block_premium": (
        "⛔ Quota Orange Premium atteint ({used}/{limit} sur 7 jours).\n\n"
        "🚀 Premium Plus : jusqu'à {limit_plus} fichiers / 7 jours.\n"
        "Contacte l'admin pour upgrader."
    ),
    "orange_msg_block_plus": (
        "⛔ Quota Orange Premium Plus atteint ({used}/{limit} sur 7 jours).\n"
        "Réessaie un peu plus tard ou contacte l'admin."
    ),
    "channel_join_msg": (
        "Pour générer un fichier, rejoins d'abord ces canaux.\n"
        "C'est gratuit. Aucun paiement, aucun abonnement payant.\n"
        "Inscris-toi, puis reviens ici et relance.\n\n"
        "{channels}"
    ),
    "channel_nudge_msg": (
        "Pour rester informé des nouveautés et mises à jour du bot, "
        "rejoins tous les canaux ci-dessous.\n"
        "C'est gratuit — aucun paiement.\n\n"
        "{channels}"
    ),
    "channel_nudge_per_day": "3",

}


async def get_setting(session: AsyncSession, key: str) -> str:
    row = await session.get(BotSetting, key)
    if row is not None:
        return row.value
    return DEFAULTS.get(key, "")


async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    row = await session.get(BotSetting, key)
    if row is None:
        row = BotSetting(key=key, value=value)
        session.add(row)
    else:
        row.value = value
    await session.flush()


async def get_int_setting(session: AsyncSession, key: str, fallback: int) -> int:
    raw = await get_setting(session, key)
    try:
        return max(0, int(str(raw).strip()))
    except ValueError:
        return fallback


async def format_ux(session: AsyncSession, key: str, **extra: str) -> str:
    """Remplit un template UX avec quotas/jours/contacts."""
    template = await get_setting(session, key) or DEFAULTS.get(key, "")
    from app.services import classic_policy as cp
    quota_free = await get_setting(session, "classic_quota_free") or cp.DEFAULTS["classic_quota_free"]
    quota_premium = await get_setting(session, "classic_quota_premium") or cp.DEFAULTS["classic_quota_premium"]
    days_free = await get_setting(session, "classic_days_free") or cp.DEFAULTS["classic_days_free"]
    days_premium = await get_setting(session, "classic_days_premium") or cp.DEFAULTS["classic_days_premium"]
    contacts = await get_setting(session, "contacts") or ""
    data = {
        "quota_free": quota_free,
        "quota_premium": quota_premium,
        "days_free": days_free,
        "days_premium": days_premium,
        "contacts": contacts,
        **extra,
    }
    try:
        return template.format(**data)
    except Exception:
        return template


async def get_public_text(session: AsyncSession) -> str:
    values = {key: await get_setting(session, key) for key in ("description", "contacts", "links")}
    return "\n\n".join(value for value in (values["description"], values["contacts"], values["links"]) if value)
