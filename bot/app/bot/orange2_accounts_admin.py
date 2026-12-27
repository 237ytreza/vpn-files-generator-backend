"""Commandes admin Orange 2 : comptes, stock, remboursement d'une livraison incertaine.

/orange2_add DOMAINE UTILISATEUR MOTDEPASSE EXPIRATION   (AAAA-MM-JJTHH:MM en UTC, ou +96h)
/orange2_list   /orange2_del ID   /orange2_stock   /orange2_release ID_LIVRAISON

Le mot de passe est chiffré (Fernet, SSH_DB_KEY) avant écriture. L'expiration est celle que l'admin lit chez le
fournisseur : jamais calculée à sa place par le bot. Réservé aux identifiants ADMIN_IDS.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

from telegram.ext import CommandHandler

from app.bot.admin import is_admin
from app.db.orange2_models import Orange2Account
from app.services import orange2_core as core
from app.services import orange2_policy as policy
from app.services import orange2_store as store
from app.services.orange2_settings import load

log = logging.getLogger(__name__)
USER_RE = re.compile(r'[A-Za-z0-9._-]{1,64}')
MAX_DAYS = 30


def parse_expiry(raw: str, now: datetime) -> datetime:
    raw = raw.strip()
    if re.fullmatch(r'\+\d{1,4}h', raw):
        expiry = now + timedelta(hours=int(raw[1:-1]))
    else:
        try:
            expiry = datetime.strptime(raw, '%Y-%m-%dT%H:%M').replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise ValueError('Expiration : AAAA-MM-JJTHH:MM (UTC) ou +96h.') from exc
    if expiry <= now:
        raise ValueError('Cette expiration est déjà passée.')
    if expiry > now + timedelta(days=MAX_DAYS):
        raise ValueError(f'Expiration limitée à {MAX_DAYS} jours.')
    return expiry


def parse_add(args: list[str], now: datetime) -> tuple[str, str, str, datetime]:
    if len(args) != 4:
        raise ValueError('Usage : /orange2_add DOMAINE UTILISATEUR MOTDEPASSE EXPIRATION')
    domain, username, password, raw_expiry = args
    policy.payload_for(domain)                                  # valide le domaine (aucune injection d'en-tête)
    if not USER_RE.fullmatch(username):
        raise ValueError('Nom d’utilisateur invalide.')
    if not 1 <= len(password) <= 128:
        raise ValueError('Mot de passe : 1 à 128 caractères sans espace.')
    return domain, username, password, parse_expiry(raw_expiry, now)


async def add(update, context) -> None:
    if not is_admin(update, context):
        return
    msg, now = update.effective_message, datetime.now(timezone.utc)
    try:
        domain, username, password, expiry = parse_add(context.args or [], now)
    except ValueError as exc:
        await msg.reply_text(str(exc))
        return
    services = context.application.bot_data
    token = services['ssh_service'].cipher.encrypt(password.encode()).decode()
    async with services['session_factory']() as session:
        row = Orange2Account(domain=domain, username=username, password_encrypted=token,
                             expires_at=store.naive_utc(expiry),
                             created_by=update.effective_user.id if update.effective_user else None)
        session.add(row)
        await session.commit()
        account_id = row.id
    try:
        await msg.delete()                                      # retire le mot de passe de la conversation
    except Exception:
        pass
    await context.bot.send_message(update.effective_chat.id,
                                   f'✅ Compte Orange 2 #{account_id} enregistré (expire {expiry:%d/%m/%Y %H:%M} UTC).')


async def list_accounts(update, context) -> None:
    if not is_admin(update, context):
        return
    now = datetime.now(timezone.utc)
    async with context.application.bot_data['session_factory']() as session:
        values = await load(session)
        rows = await store.active_accounts(session)
    pools = core.assign_pools([store.view(r) for r in rows], now, values)
    lines = ['📋 Comptes Orange 2 actifs']
    for row in sorted(rows, key=lambda r: r.expires_at, reverse=True)[:40]:
        left = policy.utc(row.expires_at) - now
        state = pools.get(row.id, 'hors service' if left.total_seconds() > 0 else 'expiré')
        lines.append(f'#{row.id} {row.domain} · reste {core.format_duration(left)} · {state}'
                     f'{" · vérifié" if row.verified_at else ""}')
    await update.effective_message.reply_text('\n'.join(lines) if len(lines) > 1 else 'Aucun compte actif.')


async def delete(update, context) -> None:
    if not is_admin(update, context):
        return
    args = context.args or []
    if len(args) != 1 or not args[0].isdigit():
        await update.effective_message.reply_text('Usage : /orange2_del ID')
        return
    async with context.application.bot_data['session_factory']() as session:
        row = await session.get(Orange2Account, int(args[0]))
        if row is None:
            await update.effective_message.reply_text('Compte introuvable.')
            return
        row.is_active = False
        await session.commit()
    await update.effective_message.reply_text(f'🗑 Compte #{args[0]} désactivé.')


async def stock(update, context) -> None:
    if not is_admin(update, context):
        return
    now = datetime.now(timezone.utc)
    async with context.application.bot_data['session_factory']() as session:
        values = await load(session)
        rows = await store.active_accounts(session)
    s = core.stock_summary([store.view(r) for r in rows], now, values)
    alert = ('🚨 Sous le minimum' if s['below_min'] else '⚠️ Sous la cible' if s['below_target'] else '✅ Objectif atteint')
    await update.effective_message.reply_text(
        f"📦 Stock Orange 2 — {alert}\n"
        f"Non expirés : {s['unexpired']}\nServables maintenant : {s['serveable']}\n"
        f"Avec ≥ {values['quota_window_hours']} h restantes : {s['long_lived']} "
        f"(minimum {values['stock_min']}, cible {values['stock_target']})\n"
        f"Dont connexion vérifiée : {s['verified_long_lived']}\n"
        f"Réservés Premium : {s['premium_reserved']}\n\n"
        'La capacité réelle dépend du fournisseur : ces chiffres ne garantissent ni vitesse ni partage simultané.')


async def release_delivery(update, context) -> None:
    if not is_admin(update, context):
        return
    args = context.args or []
    if len(args) != 1 or not args[0].isdigit():
        await update.effective_message.reply_text('Usage : /orange2_release ID_LIVRAISON (statut incertain uniquement)')
        return
    async with context.application.bot_data['session_factory']() as session:
        done = await store.admin_release(session, int(args[0]))
        await session.commit()
    await update.effective_message.reply_text('✅ Livraison remboursée.' if done else 'Aucune livraison incertaine avec cet ID.')


def register_orange2_accounts_admin(application) -> None:
    for name, handler in (('orange2_add', add), ('orange2_list', list_accounts), ('orange2_del', delete),
                          ('orange2_stock', stock), ('orange2_release', release_delivery)):
        application.add_handler(CommandHandler(name, handler))
