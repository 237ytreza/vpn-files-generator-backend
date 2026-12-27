from __future__ import annotations

import html
import traceback
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import desc, func, or_, select
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from app.db.models import Generation, GenerationStatus, ScheduledJob, SSHAccount, User
from app.services.bot_settings import format_ux, get_public_text, get_setting, set_setting
from app.services.accounts import AccountService, parse_date_dmy
from app.services.referrals import mark_referee_premium, load_config
from app.services.channels import add_channel, del_channel, list_channels


def is_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    return bool(update.effective_user and update.effective_user.id in context.application.bot_data["settings"].admin_id_set)


async def debug(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    services = context.application.bot_data
    settings = services["settings"]
    user = update.effective_user
    user_id = user.id if user else 0

    if not is_admin(update, context):
        await update.effective_message.reply_html(
            f"🔒 <b>Accès restreint aux administrateurs.</b>\n\n"
            f"Votre Telegram ID est : <code>{user_id}</code>\n\n"
            f"💡 <b>Pour activer les droits administrateur :</b>\n"
            f"1. Rendez-vous sur votre dashboard d'hébergement (Vercel, Koyeb ou Render).\n"
            f"2. Dans les variables d'environnement, configurez :\n"
            f"   <code>ADMIN_IDS={user_id}</code>\n"
            f"3. Redéployez votre application."
        )
        return

    ssh_service = services.get("ssh_service")
    session_factory = services.get("session_factory")
    templates = services.get("templates", {})

    lines = ["🔍 <b>DIAGNOSTIC SYSTÈME DU BOT</b>\n"]

    try:
        async with session_factory() as session:
            diag = await ssh_service.diagnose(session) if ssh_service else {}
            users_count = await session.scalar(select(func.count(User.id))) or 0
            gen_count = await session.scalar(select(func.count(Generation.id))) or 0
            fails = (await session.execute(
                select(Generation)
                .where(Generation.status == GenerationStatus.FAILED)
                .order_by(desc(Generation.created_at))
                .limit(3)
            )).scalars().all()

        lines.append("✅ <b>Base de données :</b> Connectée avec succès")
        lines.append(f"👥 Utilisateurs : <b>{users_count}</b> | Générations : <b>{gen_count}</b>")
        lines.append(f"🔑 Clé Fernet SSH : <code>{diag.get('key_preview', 'N/A')}</code>")
        lines.append(f"🖥️ Comptes SSH en DB : <b>{diag.get('total', 0)}</b> total | <b>{diag.get('active', 0)}</b> actifs | <b>{diag.get('valid', 0)}</b> valides")
        lines.append(f"🔓 Test Déchiffrement Fernet : <b>{diag.get('decrypt_test', 'N/A')}</b>")
        
        acc = diag.get("latest_account")
        if acc:
            lines.append(f"   → Dernier compte : #{acc.get('id')} ({acc.get('host')}) Exp: {acc.get('expires_at')}")

        if fails:
            lines.append("\n⚠️ <b>Dernières erreurs enregistrées :</b>")
            for f in fails:
                err_preview = html.escape((f.error_message or "Aucun détail"))[:160]
                date_str = f.created_at.strftime('%d/%m %H:%M:%S') if f.created_at else ""
                lines.append(f"• [{date_str}] <b>{f.vpn_type}</b> : <code>{err_preview}</code>")
        else:
            lines.append("\n✨ Aucune erreur récente dans l'historique.")

    except Exception as exc:
        lines.append(f"❌ <b>Erreur Base de données / SSH :</b> <code>{html.escape(f'{type(exc).__name__}: {exc}')}</code>")

    lines.append("\n📁 <b>Fichiers Templates :</b>")
    for name, path in templates.items():
        p = Path(path)
        status = f"OK ({p.stat().st_size} octets)" if p.is_file() else "❌ MANQUANT"
        lines.append(f"• <b>{name}</b> : {status}")

    await update.effective_message.reply_html("\n".join(lines))


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.")
        return
    async with context.application.bot_data["session_factory"]() as session:
        users = await session.scalar(select(func.count()).select_from(User))
        generations = await session.scalar(select(func.count()).select_from(Generation))
        jobs = await session.scalar(select(func.count()).select_from(ScheduledJob).where(ScheduledJob.enabled.is_(True)))
    await update.effective_message.reply_text(f"Utilisateurs : {users or 0}\nGénérations : {generations or 0}\nProgrammations actives : {jobs or 0}")


async def users(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.")
        return
    async with context.application.bot_data["session_factory"]() as session:
        rows = (await session.execute(select(User.telegram_id, User.username).order_by(User.id.desc()).limit(20))).all()
    text = "\n".join(f"{telegram_id} — @{username or '-'}" for telegram_id, username in rows) or "Aucun utilisateur."
    await update.effective_message.reply_text(text)


async def ssh(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.")
        return
    service = context.application.bot_data["ssh_service"]
    async with context.application.bot_data["session_factory"]() as session:
        account = await service.choose_for_generation(session)
    await update.effective_message.reply_text(f"Compte sélectionné : {account.country or 'inconnu'} — utilisations {account.use_count}" if account else "Aucun compte SSH valide.")



async def panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.")
        return
    await update.effective_message.reply_text(
        "Panneau administrateur\n\n"
        "/debug /stats /users /ssh /settings\n\n"
        "Premium comptes :\n"
        "/addpremium <user_id> JJ/MM/AAAA\n"
        "/delpremium <user_id>\n"
        "/alertpremium <jours>\n\n"
        "Quotas & textes UX :\n"
        "/setquota free <n> | /setquota premium <n>\n"
        "/setdays free <n> | /setdays premium <n>\n"
        "/setpremium <texte> — page /premium\n"
        "/setpremiuminvite <texte> — après gén gratuite\n"
        "/setpremiumblock <texte> — quota épuisé\n"
        "/setpremiumremind <texte> — rappel expiration\n"
        "Variables : {quota_free} {quota_premium} {days_free} {days_premium} {contacts}\n\n"
        "Développeurs : /adddev /deldev /linkdev /unlinkdev\n"
        "  /setdevguide — guide envoyé aux nouveaux DEV\n"
        "Schedule : /schedule /listschedules /unschedule\n"
        "  /setpubintro — message avant publication auto\n"
        "Messages : /mess /filemess\n"
        "Canaux : /addchannel /delchannel /listchannels\n"
        "Nudge Premium : /setpremiumnudge /setpremiumnudgecount\n"
        "Aides : /guide /helppremium /helpdev /helpux"
    )



async def _set_text(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, label: str) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.")
        return
    value = " ".join(context.args).strip()
    if not value:
        await update.effective_message.reply_text(f"Utilisation : /set_{key} votre texte")
        return
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, key, value)
        await session.commit()
    await update.effective_message.reply_text(f"{label} mis à jour.")


async def set_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_text(update, context, "description", "Description")


async def set_contacts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_text(update, context, "contacts", "Contacts")


async def set_links(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_text(update, context, "links", "Liens")


async def settings_view(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.")
        return
    async with context.application.bot_data["session_factory"]() as session:
        text = await get_public_text(session)
    await update.effective_message.reply_text(text or "Aucun texte configuré.")


async def addpremium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helppremium")
        return
    if len(context.args) < 2:
        await update.effective_message.reply_text(
            "Utilisation : /addpremium <user_id> JJ/MM/AAAA\n"
            "Exemple : /addpremium 123456789 31/12/2026\nAide : /helppremium"
        )
        return
    try:
        tid = int(context.args[0])
        expires = parse_date_dmy(context.args[1])
        expires = expires.replace(hour=23, minute=59, second=59)
    except ValueError as exc:
        await update.effective_message.reply_text(f"Paramètres invalides : {exc}\nAide : /helppremium")
        return
    accounts = AccountService()
    extra = ""
    async with context.application.bot_data["session_factory"]() as session:
        row = await accounts.add_premium(session, tid, expires, update.effective_user.id)
        granted = await mark_referee_premium(session, tid)
        await session.commit()
        if granted:
            extra = f"\nParrain crédité de {granted} j Premium (batch filleuls premium)."
    await update.effective_message.reply_text(
        f"Premium activé pour {tid} jusqu'au {row.expires_at.strftime('%d/%m/%Y %H:%M')} UTC." + extra
    )


async def delpremium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helppremium")
        return
    if not context.args or not context.args[0].lstrip("-").isdigit():
        await update.effective_message.reply_text("Utilisation : /delpremium <user_id>\nAide : /helppremium")
        return
    tid = int(context.args[0])
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        ok = await accounts.del_premium(session, tid)
        await session.commit()
    await update.effective_message.reply_text("Premium retiré." if ok else "Aucun compte premium pour cet ID.")


async def alertpremium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helppremium")
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text(
            "Utilisation : /alertpremium <jours>\n"
            "Exemple : /alertpremium 3  → avertissement 3 jours avant expiration\nAide : /helppremium"
        )
        return
    days = int(context.args[0])
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        await accounts.set_alert_days(session, days)
        await session.commit()
    await update.effective_message.reply_text(f"Alerte premium : {days} jour(s) avant expiration.")


async def adddev(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helpdev")
        return
    if not context.args or not context.args[0].lstrip("-").isdigit():
        await update.effective_message.reply_text(
            "Utilisation : /adddev <user_id>\nPuis : /linkdev <user_id> <chat_id>\nAide : /helpdev"
        )
        return
    tid = int(context.args[0])
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        await accounts.add_dev(session, tid, update.effective_user.id)
        await session.commit()

    # Message privé + guide GUIDE_DEV.md (import local = évite import circulaire)
    from app.bot.admin_pub_dev import notify_new_dev

    sent = await notify_new_dev(
        context.bot,
        context.application.bot_data["session_factory"],
        tid,
    )
    extra = (
        ""
        if sent
        else "\n⚠️ Le dev doit d'abord ouvrir le bot (/start) pour recevoir le guide en privé."
    )
    await update.effective_message.reply_text(
        f"Compte développeur créé pour {tid}.\n"
        f"Liez un groupe : /linkdev {tid} <chat_id>{extra}"
    )


async def deldev(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helpdev")
        return
    if not context.args or not context.args[0].lstrip("-").isdigit():
        await update.effective_message.reply_text("Utilisation : /deldev <user_id>\nAide : /helpdev")
        return
    tid = int(context.args[0])
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        ok = await accounts.del_dev(session, tid)
        await session.commit()
    await update.effective_message.reply_text("Développeur supprimé." if ok else "Aucun compte dev pour cet ID.")


async def linkdev(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helpdev")
        return
    if len(context.args) < 2:
        await update.effective_message.reply_text(
            "Utilisation : /linkdev <user_id> <chat_id>\nAide : /helpdev"
        )
        return
    try:
        tid = int(context.args[0])
        chat_id = int(context.args[1])
    except ValueError:
        await update.effective_message.reply_text("IDs invalides.\nAide : /helpdev")
        return
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        if not await accounts.is_dev(session, tid):
            await update.effective_message.reply_text("Ce user n'est pas développeur. /adddev d'abord.")
            return
        await accounts.link_chat(session, tid, chat_id)
        await session.commit()
    await update.effective_message.reply_text(f"Chat {chat_id} lié au dev {tid}.")


async def unlinkdev(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helpdev")
        return
    if len(context.args) < 2:
        await update.effective_message.reply_text("Utilisation : /unlinkdev <user_id> <chat_id>\nAide : /helpdev")
        return
    try:
        tid = int(context.args[0])
        chat_id = int(context.args[1])
    except ValueError:
        await update.effective_message.reply_text("IDs invalides.\nAide : /helpdev")
        return
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        ok = await accounts.unlink_chat(session, tid, chat_id)
        await session.commit()
    await update.effective_message.reply_text("Lien retiré." if ok else "Lien introuvable.")


async def schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """ /schedule <chat_id> <dev_id> <debut JJ/MM/AAAA HH:MM> <fin JJ/MM/AAAA HH:MM> <freq_h> <vpn> """
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helpschedule")
        return
    args = context.args
    # Need: chat_id dev_id date1 time1 date2 time2 freq vpn = 8 tokens
    if len(args) < 8:
        await update.effective_message.reply_text(
            "Utilisation :\n"
            "/schedule <chat_id> <dev_id> <debut> <fin> <freq_heures> <vpn>\n"
            "debut/fin = JJ/MM/AAAA HH:MM\n"
            "vpn = ehi | netmod | darktunnel | hat | random\n"
            "Exemple :\n"
            "/schedule -100123 555 01/10/2026 12:00 15/10/2026 18:00 6 random\n"
            "Aide : /helpschedule"
        )
        return
    try:
        chat_id = int(args[0])
        dev_id = int(args[1])
        start = parse_date_dmy(f"{args[2]} {args[3]}")
        end = parse_date_dmy(f"{args[4]} {args[5]}")
        freq_h = float(args[6])
        vpn = args[7].lower()
        allowed = {"ehi", "netmod", "darktunnel", "hat", "random"}
        if vpn not in allowed:
            raise ValueError(f"vpn doit être l'un de {sorted(allowed)}")
        if freq_h <= 0:
            raise ValueError("fréquence invalide")
        if end <= start:
            raise ValueError("la date de fin doit être après le début")
    except ValueError as exc:
        await update.effective_message.reply_text(f"Paramètres invalides : {exc}\nAide : /helpschedule")
        return

    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        if not await accounts.is_dev(session, dev_id):
            await update.effective_message.reply_text(f"Le user {dev_id} n'est pas développeur.")
            return
        job = ScheduledJob(
            created_by=update.effective_user.id,
            start_at=start,
            interval_seconds=int(freq_h * 3600),
            vpn_types=vpn,
            target_chat_ids=str(chat_id),
            files_per_run=1,
            caption="",
            next_run_at=start,
            dev_telegram_id=dev_id,
            end_at=end,
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
    await update.effective_message.reply_text(
        f"Programmation #{job.id} créée.\n"
        f"Chat {chat_id} | dev {dev_id} | vpn={vpn}\n"
        f"{start.strftime('%d/%m/%Y %H:%M')} → {end.strftime('%d/%m/%Y %H:%M')} toutes les {freq_h}h"
    )


async def listschedules(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helpschedule")
        return
    async with context.application.bot_data["session_factory"]() as session:
        rows = (await session.execute(select(ScheduledJob).order_by(ScheduledJob.id.desc()).limit(30))).scalars().all()
    if not rows:
        await update.effective_message.reply_text("Aucune programmation.")
        return
    lines = []
    for j in rows:
        status = "active" if j.enabled else "arrêtée"
        end = j.end_at.strftime("%d/%m %H:%M") if j.end_at else "-"
        lines.append(
            f"#{j.id} | {status} | vpn={j.vpn_types} | chat={j.target_chat_ids} | "
            f"dev={j.dev_telegram_id} | next={j.next_run_at} | fin={end}"
        )
    await update.effective_message.reply_text("\n".join(lines))


async def schedules(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await listschedules(update, context)


async def unschedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Commande réservée aux administrateurs.\nAide : /helpschedule")
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Utilisation : /unschedule <id>\nAide : /helpschedule")
        return
    async with context.application.bot_data["session_factory"]() as session:
        job = await session.get(ScheduledJob, int(context.args[0]))
        if job:
            job.enabled = False
            await session.commit()
            await update.effective_message.reply_text(f"Programmation #{job.id} arrêtée.")
        else:
            await update.effective_message.reply_text("ID introuvable.")



async def setquota(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Quota hebdomadaire des fichiers classiques : /setquota free|premium|premiumplus <n|unlimited>."""
    from app.services import classic_policy as cp
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\nAide : /helpux")
        return
    args = context.args or []
    plan = args[0].lower() if args else ""
    value = args[1].lower() if len(args) > 1 else ""
    if plan not in cp.QUOTA_KEYS or not (value.isdigit() or value in {"unlimited", "illimite", "illimité"}):
        await update.effective_message.reply_text(
            "Utilisation : /setquota free|premium|premiumplus <n|unlimited>\n"
            "Nombre de fichiers classiques par semaine (7 jours glissants).\n"
            "Défaut : free 3 · premium 7 · premiumplus unlimited"
        )
        return
    key = cp.QUOTA_KEYS[plan]
    stored = "unlimited" if not value.isdigit() else value
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, key, stored)
        await session.commit()
    await update.effective_message.reply_text(f"✅ Quota {plan} = {stored} fichier(s) / semaine")


async def setdays(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Durée des fichiers classiques : /setdays free|premium|premiumplus <jours> (0 = sans expiration)."""
    from app.services import classic_policy as cp
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\nAide : /helpux")
        return
    args = context.args or []
    plan = args[0].lower() if args else ""
    if plan not in cp.DAYS_KEYS or len(args) < 2 or not args[1].isdigit():
        await update.effective_message.reply_text(
            "Utilisation : /setdays free|premium|premiumplus <jours>\n"
            "1 = 24 h · 2 = 48 h · 0 = sans expiration\n"
            "Défaut : free 1 · premium 2\nPremium Plus : suit le compte serveur, plafond /setplushours (défaut 95 h)"
        )
        return
    key = cp.DAYS_KEYS[plan]
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, key, args[1])
        await session.commit()
    await update.effective_message.reply_text(f"✅ Durée {plan} = {args[1]} jour(s)")


async def setplushours(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Plafond (heures) des fichiers classiques Premium Plus, toujours < 96 h."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\nAide : /helpux")
        return
    args = context.args or []
    if not args or not args[0].isdigit() or not 1 <= int(args[0]) <= 95:
        await update.effective_message.reply_text("Utilisation : /setplushours <1-95>  (défaut 95)")
        return
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, "classic_plus_max_hours", args[0])
        await session.commit()
    await update.effective_message.reply_text(f"✅ Premium Plus : au plus {args[0]} h (selon le compte serveur)")


async def setwatermark(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Message coloré des fichiers gratuits (hors SocksIP).

    /setwatermark            → affiche le message actuel
    /setwatermark on|off     → active / désactive
    /setwatermark reset      → revient au texte par défaut
    /setwatermark <html>     → nouveau texte ; variables {bot_link} {admin}
    """
    from app.services import classic_policy as cp
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\nAide : /helpux")
        return
    raw = (update.effective_message.text or "").split(maxsplit=1)
    value = raw[1].strip() if len(raw) > 1 else ""
    factory = context.application.bot_data["session_factory"]
    async with factory() as session:
        if not value:
            current = await get_setting(session, "free_watermark") or cp.DEFAULT_WATERMARK
            enabled = (await get_setting(session, "free_watermark_enabled") or "1") != "0"
            await update.effective_message.reply_text(
                f"Message des fichiers gratuits : {'activé' if enabled else 'désactivé'}\n"
                "Variables : {bot_link} {admin}\n"
                "Commandes : /setwatermark on | off | reset | <html>\n\n" + current[:3500]
            )
            return
        low = value.lower()
        if low in {"on", "off"}:
            await set_setting(session, "free_watermark_enabled", "1" if low == "on" else "0")
            reply = f"✅ Message gratuit {'activé' if low == 'on' else 'désactivé'}"
        elif low == "reset":
            await set_setting(session, "free_watermark", "")
            reply = "✅ Texte par défaut rétabli"
        else:
            await set_setting(session, "free_watermark", value)
            reply = "✅ Nouveau message enregistré"
        await session.commit()
    await update.effective_message.reply_text(reply)


async def _set_ux_text(update: Update, context: ContextTypes.DEFAULT_TYPE, key: str, label: str) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\nAide : /helpux")
        return
    value = " ".join(context.args).strip()
    if not value:
        async with context.application.bot_data["session_factory"]() as session:
            current = await get_setting(session, key)
        await update.effective_message.reply_text(
            f"Utilisation : /{label} <texte>\n"
            f"Variables : {{quota_free}} {{quota_premium}} {{days_free}} {{days_premium}} {{contacts}}\n\n"
            f"Valeur actuelle :\n{current or '(défaut)'}"
        )
        return
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, key, value)
        await session.commit()
    await update.effective_message.reply_text(f"Texte « {key} » mis à jour.")


async def setpremium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_ux_text(update, context, "premium_page", "setpremium")


async def setpremiuminvite(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_ux_text(update, context, "premium_invite", "setpremiuminvite")


async def setpremiumblock(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_ux_text(update, context, "premium_block", "setpremiumblock")


async def setpremiumremind(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _set_ux_text(update, context, "premium_remind", "setpremiumremind")



async def mess(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Pied de page affiché sous chaque réponse du bot."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\nAide : /guide")
        return
    value = " ".join(context.args).strip()
    # support multi-line: if user sends only /mess, show current; else full text after command
    if not value:
        async with context.application.bot_data["session_factory"]() as session:
            current = await get_setting(session, "mess")
        await update.effective_message.reply_text(
            "Utilisation : /mess <texte>\n"
            "Ce texte est ajouté sous **chaque** réponse du bot, dans un cadre.\n\n"
            f"Valeur actuelle :\n{current or '(vide)'}"
        )
        return
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, "mess", value)
        await session.commit()
    await update.effective_message.reply_text(
        "Message global (/mess) enregistré.\n"
        "Il apparaîtra sous les prochaines réponses du bot."
    )


async def filemess(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Message embarqué dans les fichiers VPN générés."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\nAide : /guide")
        return
    value = " ".join(context.args).strip()
    if not value:
        async with context.application.bot_data["session_factory"]() as session:
            current = await get_setting(session, "file_message")
        await update.effective_message.reply_text(
            "Utilisation : /filemess <texte>\n"
            "Ce texte devient le configmessage des fichiers générés "
            "(prioritaire sur le tirage aléatoire).\n"
            "HTML possible selon le format VPN.\n\n"
            f"Valeur actuelle :\n{current or '(vide = tirage aléatoire)'}"
        )
        return
    if value in {"-", "clear", "reset", "off"}:
        value = ""
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, "file_message", value)
        await session.commit()
    await update.effective_message.reply_text(
        "Message des fichiers (/filemess) "
        + ("effacé — retour au tirage aléatoire." if not value else "enregistré.")
    )


async def guide(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Guide de prise en main pour gérer le bot."""
    text = (
        "📘 <b>Guide de prise en main</b>\n\n"
        "<b>1. Utilisateur</b>\n/parrainage — lien + partage réseaux\n"
        "/start — générer (VPN → pays → réseau)\n"
        "/status — quota et compte\n"
        "/premium — offre Premium\n"
        "/cancel — annuler\n\n"
        "<b>2. Comptes</b>\n"
        "/addpremium <id> JJ/MM/AAAA · /delpremium\n"
        "/adddev <id> · /deldev · /linkdev · /unlinkdev\n"
        "/alertpremium <jours>\n\n"
        "<b>3. Quotas & parrainage</b>\n/setreferral — config récompenses\n"
        "/setquota free|premium <n>\n"
        "/setdays free|premium <n>\n\n"
        "<b>4. Messages & marque</b>\n"
        "/mess <texte> — pied de page (3 lignes vides avant le cadre)\n"
        "/filemess <texte> — message dans les fichiers VPN\n"
        "/setpremium* — textes conversion\n"
        "/setpremiumnudge <texte> — invitation auto non-premium\n"
        "/setpremiumnudgecount <n> — fois/semaine (défaut 3)\n\n"
        "<b>5. Canaux obligatoires</b>\n"
        "/addchannel <chat_id> [lien] [titre]\n"
        "/delchannel <chat_id> · /listchannels\n"
        "Avant chaque génération, l'user doit être abonné.\n"
        "Le bot doit être <b>admin</b> du canal.\n\n"
        "<b>6. Schedule</b>\n"
        "/schedule · /listschedules · /unschedule\n\n"
        "<b>7. Dev</b>\n"
        "/dev · payloads · sni · ssh · congmess\n\n"
        "<b>8. Diagnostic</b>\n"
        "/debug · /stats · /panel · /guide\n\n"
        "<b>Premium</b> : SSH Europe · meilleurs payloads · quota/durée configurables"
    )
    await update.effective_message.reply_html(text)



async def addchannel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """ /addchannel <chat_id> [invite_link] [titre...] """
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\n/guide")
        return
    if not context.args:
        await update.effective_message.reply_text(
            "Utilisation :\n"
            "/addchannel <chat_id> [lien_invitation] [titre]\n"
            "Exemple :\n"
            "/addchannel -1001234567890 https://t.me/+AbCd Mon Canal\n\n"
            "Le bot doit être administrateur du canal."
        )
        return
    try:
        chat_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text("chat_id invalide (nombre, souvent -100...).")
        return
    invite = ""
    title = ""
    rest = context.args[1:]
    if rest:
        if rest[0].startswith("http"):
            invite = rest[0]
            title = " ".join(rest[1:]).strip()
        else:
            title = " ".join(rest).strip()
    if not title:
        title = str(chat_id)
    async with context.application.bot_data["session_factory"]() as session:
        row = await add_channel(session, chat_id, title=title, invite_link=invite)
        await session.commit()
    await update.effective_message.reply_text(
        f"Canal obligatoire ajouté :\n"
        f"{row.title} ({row.chat_id})\n"
        f"Lien : {row.invite_link or '—'}"
    )


async def delchannel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\n/guide")
        return
    if not context.args:
        await update.effective_message.reply_text("Utilisation : /delchannel <chat_id>")
        return
    try:
        chat_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text("chat_id invalide.")
        return
    async with context.application.bot_data["session_factory"]() as session:
        ok = await del_channel(session, chat_id)
        await session.commit()
    await update.effective_message.reply_text("Canal retiré." if ok else "Canal introuvable.")


async def listchannels(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\n/guide")
        return
    async with context.application.bot_data["session_factory"]() as session:
        rows = await list_channels(session)
    if not rows:
        await update.effective_message.reply_text("Aucun canal obligatoire.")
        return
    lines = [f"• {r.title} | {r.chat_id} | {r.invite_link or 'sans lien'}" for r in rows]
    await update.effective_message.reply_text("Canaux obligatoires :\n" + "\n".join(lines))


async def setpremiumnudge(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Message d'incitation Premium (3×/semaine pour les non-premium)."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\n/guide")
        return
    value = " ".join(context.args).strip()
    if not value:
        async with context.application.bot_data["session_factory"]() as session:
            current = await get_setting(session, "premium_nudge")
            per = await get_setting(session, "premium_nudge_per_week")
        await update.effective_message.reply_text(
            "Utilisation :\n"
            "/setpremiumnudge <texte>\n"
            "/setpremiumnudgecount <n>  (défaut 3 envois/semaine)\n\n"
            f"Fréquence : {per or '3'}/semaine\n"
            f"Texte actuel :\n{current or '(défaut)'}"
        )
        return
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, "premium_nudge", value)
        await session.commit()
    await update.effective_message.reply_text("Message nudge Premium enregistré.")


async def setpremiumnudgecount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\n/guide")
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Utilisation : /setpremiumnudgecount <n>")
        return
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, "premium_nudge_per_week", context.args[0])
        await session.commit()
    await update.effective_message.reply_text(f"Nudge Premium : {context.args[0]} fois / semaine max.")




async def setchannelmsg(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Texte affiché quand l'user n'est pas dans les canaux (génération /gen, Orange…)."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.")
        return
    raw = update.effective_message.text or ""
    parts = raw.split(maxsplit=1)
    value = parts[1].strip() if len(parts) > 1 else ""
    if not value:
        async with context.application.bot_data["session_factory"]() as session:
            current = await get_setting(session, "channel_join_msg")
        await update.effective_message.reply_text(
            "Utilisation :\n"
            "/setchannelmsg <texte>\n"
            "Place {channels} pour la liste des liens.\n"
            "/setchannelmsg -  → texte par défaut\n\n"
            f"Texte actuel :\n{current or '(défaut code)'}"
        )
        return
    async with context.application.bot_data["session_factory"]() as session:
        if value == "-":
            from app.services.bot_settings import DEFAULTS
            await set_setting(
                session, "channel_join_msg", DEFAULTS.get("channel_join_msg", "")
            )
        else:
            await set_setting(session, "channel_join_msg", value)
        await session.commit()
    await update.effective_message.reply_text("Message canaux (génération) enregistré.")


async def setchannelnudge(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Rappel privé auto (cron) pour les users hors canaux obligatoires."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.")
        return
    raw = update.effective_message.text or ""
    parts = raw.split(maxsplit=1)
    value = parts[1].strip() if len(parts) > 1 else ""
    if not value:
        async with context.application.bot_data["session_factory"]() as session:
            current = await get_setting(session, "channel_nudge_msg")
        await update.effective_message.reply_text(
            "Utilisation :\n"
            "/setchannelnudge <texte>\n"
            "Place {channels} pour la liste des liens.\n"
            "/setchannelnudge -  → texte par défaut\n\n"
            f"Texte actuel :\n{current or '(défaut code)'}"
        )
        return
    async with context.application.bot_data["session_factory"]() as session:
        if value == "-":
            from app.services.bot_settings import DEFAULTS
            await set_setting(
                session, "channel_nudge_msg", DEFAULTS.get("channel_nudge_msg", "")
            )
        else:
            await set_setting(session, "channel_nudge_msg", value)
        await session.commit()
    await update.effective_message.reply_text("Message nudge canaux enregistré.")



async def setreferral(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Configure les récompenses de parrainage.

    /setreferral          → affiche les valeurs
    /setreferral batch 5 3
    /setreferral premium_batch 5 3
    /setreferral referee 3
    /setreferral cap 20
    /setreferral share Texte avec {link}
    """
    if not is_admin(update, context):
        await update.effective_message.reply_text("Réservé admin.\n/guide")
        return
    from app.services.bot_settings import get_setting, set_setting
    from app.services.referrals import load_config

    args = context.args or []
    async with context.application.bot_data["session_factory"]() as session:
        if not args:
            cfg = await load_config(session)
            share = await get_setting(session, "ref_share_text")
            await update.effective_message.reply_text(
                "Parrainage — configuration\n\n"
                f"batch : {cfg.batch_size} filleuls → {cfg.batch_reward_days} j\n"
                f"premium_batch : {cfg.premium_batch_size} filleuls premium → {cfg.premium_batch_reward_days} j\n"
                f"referee : {cfg.referee_bonus_days} j pour le filleul\n"
                f"cap mensuel parrain : {cfg.monthly_cap_days} j\n"
                f"share : {share}\n\n"
                "Commandes :\n"
                "/setreferral batch <n_filleuls> <jours>\n"
                "/setreferral premium_batch <n> <jours>\n"
                "/setreferral referee <jours>\n"
                "/setreferral cap <jours_max_mois>\n"
                "/setreferral share <texte avec {link}>"
            )
            return
        key = args[0].lower()
        if key == "batch" and len(args) >= 3 and args[1].isdigit() and args[2].isdigit():
            await set_setting(session, "ref_batch_size", args[1])
            await set_setting(session, "ref_batch_days", args[2])
            await session.commit()
            await update.effective_message.reply_text(f"Batch : {args[1]} filleuls → {args[2]} j Premium parrain.")
        elif key == "premium_batch" and len(args) >= 3 and args[1].isdigit() and args[2].isdigit():
            await set_setting(session, "ref_premium_batch_size", args[1])
            await set_setting(session, "ref_premium_batch_days", args[2])
            await session.commit()
            await update.effective_message.reply_text(
                f"Premium batch : {args[1]} filleuls premium → {args[2]} j parrain."
            )
        elif key == "referee" and len(args) >= 2 and args[1].isdigit():
            await set_setting(session, "ref_referee_days", args[1])
            await session.commit()
            await update.effective_message.reply_text(f"Bonus filleul : {args[1]} j Premium.")
        elif key == "cap" and len(args) >= 2 and args[1].isdigit():
            await set_setting(session, "ref_monthly_cap_days", args[1])
            await session.commit()
            await update.effective_message.reply_text(f"Plafond mensuel parrainage : {args[1]} j.")
        elif key == "share" and len(args) >= 2:
            text = " ".join(args[1:])
            await set_setting(session, "ref_share_text", text)
            await session.commit()
            await update.effective_message.reply_text("Texte de partage enregistré.")
        else:
            await update.effective_message.reply_text(
                "Utilisation :\n"
                "/setreferral\n"
                "/setreferral batch 5 3\n"
                "/setreferral premium_batch 5 3\n"
                "/setreferral referee 3\n"
                "/setreferral cap 20\n"
                "/setreferral share Texte {link}"
            )


# ---------------------------------------------------------------------------
# Premium Plus + quotas Orange
# ---------------------------------------------------------------------------

async def addpremiumplus(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        return
    args = context.args or []
    if len(args) < 2:
        await update.effective_message.reply_text(
            "Usage : /addpremiumplus <telegram_id> <jours>\n"
            "Exemple : /addpremiumplus 123456789 30"
        )
        return
    try:
        tid = int(args[0])
        days = int(args[1])
    except ValueError:
        await update.effective_message.reply_text("telegram_id et jours doivent être des entiers.")
        return
    if days < 1:
        await update.effective_message.reply_text("jours >= 1")
        return
    from datetime import timedelta
    from app.services.accounts import AccountService, utcnow
    expires = utcnow() + timedelta(days=days)
    sf = context.application.bot_data["session_factory"]
    uid = update.effective_user.id if update.effective_user else 0
    async with sf() as session:
        row = await AccountService().add_premium_plus(session, tid, expires, uid)
        await session.commit()
    await update.effective_message.reply_text(
        f"✅ Premium Plus pour {tid} jusqu'au {row.expires_at.strftime('%d/%m/%Y %H:%M')} UTC"
    )


async def delpremiumplus(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        return
    args = context.args or []
    if not args:
        await update.effective_message.reply_text("Usage : /delpremiumplus <telegram_id>")
        return
    try:
        tid = int(args[0])
    except ValueError:
        await update.effective_message.reply_text("telegram_id invalide")
        return
    from app.services.accounts import AccountService
    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        ok = await AccountService().del_premium_plus(session, tid)
        await session.commit()
    await update.effective_message.reply_text(
        f"{'🗑 Premium Plus retiré' if ok else 'Aucun Premium Plus'} pour {tid}"
    )


async def setorangequota(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        return
    text = (update.effective_message.text or "").split(maxsplit=1)
    body = text[1] if len(text) > 1 else ""
    if not body.strip():
        await update.effective_message.reply_text(
            "Usage : /setorangequota free=1 premium=3 premiumplus=21\n"
            "/showorangequota"
        )
        return
    import re
    from app.services.bot_settings import set_setting
    mapping = {
        "free": "orange_quota_free",
        "premium": "orange_quota_premium",
        "premiumplus": "orange_quota_premiumplus",
    }
    found = {}
    for m in re.finditer(r"(free|premiumplus|premium)\s*=\s*(\d+)", body, re.I):
        found[m.group(1).lower()] = m.group(2)
    if not found:
        await update.effective_message.reply_text("Aucun quota reconnu (free= / premium= / premiumplus=).")
        return
    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        for k, v in found.items():
            await set_setting(session, mapping[k if k != "premiumplus" else "premiumplus"], v)
        await session.commit()
    await update.effective_message.reply_text(
        "✅ Quotas Orange mis à jour : " + ", ".join(f"{k}={v}" for k, v in found.items())
    )


async def showorangequota(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update, context):
        return
    from app.services.bot_settings import get_setting
    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        lines = []
        for label, key, default in (
            ("free", "orange_quota_free", "1"),
            ("premium", "orange_quota_premium", "3"),
            ("premiumplus", "orange_quota_premiumplus", "21"),
        ):
            val = await get_setting(session, key) or default
            lines.append(f"{label} = {val} / 7 jours glissants")
    await update.effective_message.reply_text("🍊 Quotas Orange\n" + "\n".join(lines))


async def setorangequotamsg(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """ /setorangequotamsg remaining|block_free|block_premium|block_plus <texte> """
    if not is_admin(update, context):
        return
    text = (update.effective_message.text or "")
    parts = text.split(maxsplit=2)
    if len(parts) < 3:
        await update.effective_message.reply_text(
            "Usage : /setorangequotamsg <remaining|block_free|block_premium|block_plus> <texte>\n"
            "Variables : {remaining} {limit} {used} {limit_plus} {plan}"
        )
        return
    kind, body = parts[1].lower(), parts[2]
    key_map = {
        "remaining": "orange_msg_remaining",
        "block_free": "orange_msg_block_free",
        "block_premium": "orange_msg_block_premium",
        "block_plus": "orange_msg_block_plus",
    }
    if kind not in key_map:
        await update.effective_message.reply_text("Type invalide.")
        return
    from app.services.bot_settings import set_setting
    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        await set_setting(session, key_map[kind], body)
        await session.commit()
    await update.effective_message.reply_text(f"✅ Message {kind} enregistré.")


async def _orange_set_text(update, context, key, command):
    if not is_admin(update, context) or update.effective_message is None:
        return
    parts = (update.effective_message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await update.effective_message.reply_text(f"Usage : /{command} <texte> — variable : {{count}}")
        return
    value = parts[1].strip()
    limit = 20 if key == "orange_server_prefix" else 3500
    if len(value) > limit:
        await update.effective_message.reply_text(f"Texte trop long : maximum {limit} caractères.")
        return
    async with context.application.bot_data["session_factory"]() as session:
        await set_setting(session, key, value)
        await session.commit()
    await update.effective_message.reply_text("Paramètre Orange mis à jour.")


async def _orange_show_text(update, context, key):
    if not is_admin(update, context) or update.effective_message is None:
        return
    async with context.application.bot_data["session_factory"]() as session:
        value = await get_setting(session, key)
    await update.effective_message.reply_text(value or "Non configuré", parse_mode=None)


async def setorangeservermsg(update, context):
    await _orange_set_text(update, context, "orange_server_select_msg", "setorangeservermsg")


async def showorangeservermsg(update, context):
    await _orange_show_text(update, context, "orange_server_select_msg")


async def setorangebroadcastmsg(update, context):
    await _orange_set_text(update, context, "orange_renewal_broadcast_msg", "setorangebroadcastmsg")


async def showorangebroadcastmsg(update, context):
    await _orange_show_text(update, context, "orange_renewal_broadcast_msg")


async def setorangeserverprefix(update, context):
    await _orange_set_text(update, context, "orange_server_prefix", "setorangeserverprefix")


async def testorangebroadcast(update, context):
    # Preview only; never sends to the user list or modifies the broadcast lock.
    if not is_admin(update, context) or update.effective_message is None:
        return
    async with context.application.bot_data["session_factory"]() as session:
        value = await get_setting(session, "orange_renewal_broadcast_msg")
    await update.effective_message.reply_text(value.replace("{count}", "1"), parse_mode=None)
