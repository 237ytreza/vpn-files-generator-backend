"""Parcours utilisateur Orange 2 (aucun nom de protocole dans les messages).

menu → [quota atteint : message marketing + boutons] → NetMod / Dark Tunnel → liste de serveurs
→ clic : réservation (commit) → génération (chaîne MTN) → envoi → confirmation, ou libération.
Rien n'est débité avant le clic sur un serveur.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputFile, Update
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter
from telegram.ext import CallbackQueryHandler, CommandHandler, ContextTypes

from app.bot.reply import send_text
from app.services import orange2_core as core
from app.services import orange2_generation as gen
from app.services import orange2_policy as policy
from app.services import orange2_store as store
from app.services import orange_quota
from app.services.bot_settings import format_ux, get_setting
from app.services.orange2_settings import load

log = logging.getLogger(__name__)
CALLBACK_PATTERN = r'^o2(?:m|prem|a:(?:nm|dt|np)|s:(?:nm|dt|np):\d+)$'


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _services(context):
    return context.application.bot_data


async def _plan(session, context, user_id: int) -> str:
    admins = _services(context)['settings'].admin_id_set
    return core.normalize_plan(await orange_quota.resolve_plan(session, user_id, admins))


def _text(template: str, values: dict, used: int, limit, count: int) -> str:
    plus_quota = values['premiumplus_quota']
    return template.format(
        used=used, limit='∞' if limit is None else limit, window_hours=values['quota_window_hours'],
        premium_quota=values['premium_quota'], premium_hours=values['premium_hours'],
        plus_quota='illimitées' if plus_quota == 'unlimited' else plus_quota,
        plus_hours=values['premiumplus_hours'], count=count)


async def _block(msg, values: dict, plan: str, quota, count: int) -> None:
    template = values['block_free'] if plan == 'free' else values['block_premium']
    body = _text(template, values, quota.used, quota.limit, count)
    if quota.retry_at:
        body += f'\n\n⏳ Prochain fichier possible vers {policy.utc(quota.retry_at):%H:%M} UTC.'
    rows = []
    if plan != 'premiumplus':
        rows.append([InlineKeyboardButton('⭐ Offres Premium', callback_data=core.CB_PREMIUM)])
    contact = values['admin_username'].lstrip('@')
    rows.append([InlineKeyboardButton('💬 Contacter l’administrateur', url=f'https://t.me/{contact}')])
    await msg.reply_text(body, reply_markup=InlineKeyboardMarkup(rows))


def _apps_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton('📱 NetMod', callback_data=core.cb_app(core.APP_NETMOD)),
            InlineKeyboardButton('🌑 Dark Tunnel', callback_data=core.cb_app(core.APP_DARKTUNNEL)),
        ],
        [
            InlineKeyboardButton('🟣 NPV Tunnel', callback_data=core.cb_app(core.APP_NPVT)),
        ],
    ])


async def _context(update: Update):
    """-> (message, user) en gérant bouton inline et commande."""
    query = update.callback_query
    if query is not None:
        await query.answer()
    return (query.message if query else update.effective_message), update.effective_user


async def on_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, user = await _context(update)
    if msg is None or user is None:
        return
    now = _now()
    async with _services(context)['session_factory']() as session:
        values = await load(session)
        plan = await _plan(session, context, user.id)
        quota = await store.status_for_menu(session, user.id, plan, now, values)
        count = len(core.visible_accounts(plan, [store.view(a) for a in await store.active_accounts(session)], now, values))
    if not quota.allowed:
        await _block(msg, values, plan, quota, count)
        return
    await msg.reply_text('Choisissez votre application :', reply_markup=_apps_keyboard())


async def on_premium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    msg, _ = await _context(update)
    sf = _services(context)['session_factory']
    async with sf() as session:
        page = await format_ux(session, 'premium_page')
    await send_text(msg, page or 'Offre Premium — contactez l’administrateur.', session_factory=sf, html=True)


async def on_app(update: Update, context: ContextTypes.DEFAULT_TYPE, app: str) -> None:
    msg, user = await _context(update)
    if msg is None or user is None:
        return
    now = _now()
    async with _services(context)['session_factory']() as session:
        values = await load(session)
        plan = await _plan(session, context, user.id)
        quota = await store.status_for_menu(session, user.id, plan, now, values)
        accounts = core.visible_accounts(plan, [store.view(a) for a in await store.active_accounts(session)], now, values)
    if not quota.allowed:
        await _block(msg, values, plan, quota, len(accounts))
        return
    if app == core.APP_DARKTUNNEL and (values['darktunnel_enabled'] != '1' or not gen.template_available(app)):
        await msg.reply_text('Dark Tunnel sera disponible prochainement. Choisissez NetMod pour générer votre fichier maintenant.',
                             reply_markup=_apps_keyboard())
        return
    if not gen.template_available(app):
        log.error('orange2: modèle %s introuvable', gen.template_path(app))
        await msg.reply_text('Ce service est momentanément indisponible. Réessayez plus tard.')
        return
    if not accounts:
        await msg.reply_text('Aucun serveur disponible pour le moment. Réessayez dans quelques minutes.')
        return
    prefix = values['server_prefix']
    buttons = [InlineKeyboardButton(core.server_label(prefix, a, plan, now, values), callback_data=core.cb_server(app, a.id))
               for a in accounts[:80]]
    await msg.reply_text(_text(values['server_message'], values, quota.used, quota.limit, len(accounts)),
                         reply_markup=InlineKeyboardMarkup([buttons[i:i + 2] for i in range(0, len(buttons), 2)]))


async def on_server(update: Update, context: ContextTypes.DEFAULT_TYPE, app: str, account_id: int) -> None:
    query = update.callback_query
    msg, user = await _context(update)
    if msg is None or user is None or query is None:
        return
    services = _services(context)
    sf, now = services['session_factory'], _now()
    try:
        async with sf() as session:
            values = await load(session)
            plan = await _plan(session, context, user.id)
            file_message = (await get_setting(session, 'file_message') or '').strip()
            reservation = await store.reserve(session, telegram_id=user.id, plan=plan, app=app, account_id=account_id,
                                              request_key=query.id, values=values, now=now)
            await session.commit()
    except Exception:
        log.exception('orange2: réservation impossible')
        await msg.reply_text('Service momentanément indisponible. Réessayez dans un instant.')
        return
    decision = reservation.decision
    if decision.kind != 'ok':
        await _refuse(msg, decision, values, plan, user.id, context, now)
        return

    delivery_id, account, artifact = reservation.delivery_id, reservation.account, None
    outcome, note = 'release', 'échec'
    try:
        password = services['ssh_service'].cipher.decrypt(account.password_encrypted.encode()).decode()
        fields = core.generation_fields(
            domain=account.domain, username=account.username, password=password, file_expiry=decision.file_expiry,
            message=file_message, ssh_host=account.ssh_host, ssh_port=account.ssh_port)
        artifact = await gen.generate_file(services['generator'], app, fields, f'ORANGE2_{app}_{delivery_id}')
        caption = core.caption(values['server_prefix'], account.id, decision.file_expiry - policy.utc(now),
                               core.quota_line(plan, reservation.used_after, values))
        await msg.reply_document(InputFile(artifact.path.read_bytes(), filename=core.PUBLIC_FILENAMES[app]),
                                 caption=caption[:1024])
        outcome = 'confirm'
    except (BadRequest, Forbidden, RetryAfter) as exc:        # refus certain : fichier non remis
        note = f'telegram: {type(exc).__name__}'
        log.warning('orange2 %s: refus Telegram (%s)', delivery_id, note)
    except NetworkError as exc:                                # BadRequest traité plus haut : réseau/timeout
        outcome, note = 'uncertain', f'envoi incertain: {type(exc).__name__}'
        log.warning('orange2 %s: %s', delivery_id, note)
    except Exception as exc:                                   # génération, déchiffrement du secret, lecture
        note = f'{type(exc).__name__}: {exc}'
        log.exception('orange2 %s: génération impossible', delivery_id)
    finally:
        if artifact is not None:
            for path in (artifact.path, artifact.modified_template_path):
                try:
                    if path and path.exists():
                        path.unlink()
                except OSError:
                    pass
    try:
        async with sf() as session:
            if outcome == 'confirm':
                await store.confirm(session, delivery_id, _now())
            elif outcome == 'uncertain':
                await store.mark_uncertain(session, delivery_id, note)
            else:
                await store.release(session, delivery_id, note)
            await session.commit()
    except Exception:
        log.exception('orange2 %s: état final non enregistré (sera marqué incertain)', delivery_id)
    if outcome == 'uncertain':
        await _safe_reply(msg, 'L’envoi a pris trop de temps. Si le fichier n’est pas arrivé, contactez l’administrateur.')
    elif outcome == 'release':
        await _safe_reply(msg, 'La génération a échoué, votre quota n’a pas été consommé. Choisissez un autre serveur.')


async def _safe_reply(msg, text: str) -> None:
    try:
        await msg.reply_text(text)
    except Exception:
        log.exception('orange2: réponse impossible')


async def _refuse(msg, decision, values, plan, user_id, context, now) -> None:
    if decision.kind == 'duplicate':
        return                                                  # même clic déjà traité (relivraison Telegram)
    if decision.kind == 'busy':
        await msg.reply_text('⏳ Une génération est déjà en cours. Patientez quelques secondes.')
    elif decision.kind == 'quota':
        async with _services(context)['session_factory']() as session:
            quota = await store.status_for_menu(session, user_id, plan, now, values)
        await _block(msg, values, plan, quota, 0)
    else:
        await msg.reply_text('Ce serveur n’est plus disponible. Rouvrez la liste pour l’actualiser.')


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    parsed = core.parse_callback(query.data or '') if query else None
    if parsed is None:
        return
    action, app, account_id = parsed
    if action == 'menu':
        await on_menu(update, context)
    elif action == 'premium':
        await on_premium(update, context)
    elif action == 'app':
        await on_app(update, context, app)
    else:
        await on_server(update, context, app, account_id)


def register_orange2_flow(application) -> None:
    application.add_handler(CommandHandler('orange2', on_menu))
    application.add_handler(CallbackQueryHandler(on_callback, pattern=CALLBACK_PATTERN))
