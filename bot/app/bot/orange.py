"""
Orange ILLIMITÉ :
  - Paramètres admin (/addorange) prioritaires sur le scraping
  - Fallback fichiers scrapés (file_type=orange, < 4h30)

Commandes admin :
  /addorange id=… serverName=… Host=… path=… expiry=<minutes>
  /listorange
  /delorange <id>
  /addlist /dellist /listscrape
"""
from __future__ import annotations

import json
import logging
import random
import re
from datetime import datetime, timedelta, timezone
from io import BytesIO

from sqlalchemy import select, or_, and_, func, text
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from app.bot.admin import is_admin
from app.db.models import OrangeAdminConfig, OrangeFile, ScrapeChannel
from app.services import orange_quota
from app.services.bot_settings import get_setting
from app.services.orange_template import (
    generate_orange_dark,
    load_template_defaults,
    parse_addorange_args,
)

log = logging.getLogger(__name__)

ORANGE_MAX_AGE = timedelta(hours=4, minutes=30)
ORANGE_BTN_TEXT = "ORANGE ILLIMITE RAPIDE"
ORANGE_PUBLIC_NAME = "ORANGE_ILLIMITE_RAPIDE.dark"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    """Normalise naive/aware pour comparaisons expire_at (TIMESTAMPTZ Supabase)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _not_expired(expire_at: datetime | None) -> bool:
    if expire_at is None:
        return True  # legacy row sans expire_at
    return _as_utc(expire_at) > _utc_now()


def orange_host_ok(content: str) -> bool:
    """Refuse VLESS simples dont host ne finit pas par .run.app. Ytreza: confiance ingest."""
    import base64
    import json as _json

    text = (content or "").strip()
    if not text:
        return False
    if "://" not in text:
        return True
    try:
        body = "".join(text.split("://", 1)[1].split())
        pad = "=" * (-len(body) % 4)
        data = _json.loads(base64.b64decode(body + pad).decode("utf-8", errors="replace"))
    except Exception:
        return True
    if not isinstance(data, dict) or "encryptedLockedConfig" in data:
        return True
    hosts: list[str] = []
    host_keys = {"host", "serverhost"}

    def walk(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if str(k).lower() in host_keys:
                    if isinstance(v, str) and v.strip():
                        hosts.append(v.strip())
                    elif isinstance(v, dict) and "__bytes_utf8__" in v:
                        hosts.append(str(v["__bytes_utf8__"]).strip())
                walk(v)
        elif isinstance(obj, list):
            for it in obj:
                walk(it)

    walk(data)
    if not hosts:
        return False
    return all(h.lower().endswith(".run.app") for h in hosts)


ORANGE_CALLBACK = "orange_illimite"
ORANGE_EMPTY_MSG = (
    "DESOLE AUCUN FICHIER ORANGE ILLIMITE RAPIDE DISPONIBLE "
    "POUR L INSTANT PATIENTER QUELQUES MINUTES AVANT RENOUVELLEMENT"
)
DEFAULT_EXPIRY_MINUTES = 240  # 4 h


def orange_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(ORANGE_BTN_TEXT, callback_data=ORANGE_CALLBACK)]]
    )


def merge_reply_markup(existing, extra: InlineKeyboardMarkup) -> InlineKeyboardMarkup:
    rows = []
    if existing and getattr(existing, "inline_keyboard", None):
        rows.extend([list(r) for r in existing.inline_keyboard])
    rows.extend([list(r) for r in extra.inline_keyboard])
    return InlineKeyboardMarkup(rows)


# ---------------------------------------------------------------------------
# Helpers pour la sélection multi-serveurs
# ---------------------------------------------------------------------------

def server_expiry(row: OrangeFile) -> datetime | None:
    """Retourne la date d'expiration normalisée UTC (expire_at ou created_at + 4h30)."""
    if row.expire_at is not None:
        return _as_utc(row.expire_at)
    if row.created_at is not None:
        return _as_utc(row.created_at) + ORANGE_MAX_AGE
    return None


def server_available(row: OrangeFile, now: datetime) -> bool:
    """True si le fichier est de type orange, non expiré et hébergé sur Google Cloud Run."""
    if (row.file_type or "").strip().lower() != "orange":
        return False
    exp = server_expiry(row)
    if exp is not None and exp <= now:
        return False
    return orange_host_ok(row.content or "")


def remaining_minutes(row: OrangeFile, now: datetime) -> int:
    """Nombre de minutes restantes avant expiration (minimum 0)."""
    exp = server_expiry(row)
    if exp is None:
        return 0
    delta = exp - now
    mins = int(delta.total_seconds() // 60)
    return max(0, mins)


def build_server_selection_keyboard(
    servers: list[OrangeFile],
    now: datetime,
    prefix: str = "Srv-",
) -> InlineKeyboardMarkup:
    """
    Génère un clavier inline à 2 boutons par ligne :
    Format C : [Srv-12 | 185 min]
    """
    buttons: list[InlineKeyboardButton] = []
    for srv in servers:
        mins = remaining_minutes(srv, now)
        label = f"{prefix}{srv.id} | {mins} min"
        callback = f"orange_srv:{srv.id}"
        buttons.append(InlineKeyboardButton(label, callback_data=callback))

    rows: list[list[InlineKeyboardButton]] = [
        buttons[i : i + 2] for i in range(0, len(buttons), 2)
    ]
    return InlineKeyboardMarkup(rows)


# ---------------------------------------------------------------------------
# Commandes admin : templates /addorange, /listorange, /delorange
# ---------------------------------------------------------------------------

async def addorange(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/addorange id=… serverName=… Host=… path=… expiry=<minutes>"""
    if not is_admin(update, context):
        await update.effective_message.reply_text("⛔ Réservé aux administrateurs.")
        return

    text_msg = update.effective_message.text or ""
    parts = text_msg.split(None, 1)
    args_str = parts[1] if len(parts) > 1 else ""

    try:
        parsed = parse_addorange_args(args_str)
    except ValueError as e:
        defaults = load_template_defaults()
        await update.effective_message.reply_text(
            f"❌ {e}\n\n"
            "Format attendu :\n"
            "/addorange id=1 serverName=mon-sni.com Host=mon-host.run.app path=/vless expiry=240\n\n"
            f"Valeurs par défaut du template :\n"
            f"• serverName : {defaults.get('serverName') or '(vide)'}\n"
            f"• Host       : {defaults.get('Host') or '(vide)'}\n"
            f"• path       : {defaults.get('path') or '(vide)'}\n"
            f"• expiry     : {DEFAULT_EXPIRY_MINUTES} min"
        )
        return

    config_id = parsed["id"]
    expiry_min = parsed.get("expiry_minutes") or DEFAULT_EXPIRY_MINUTES
    now = _utc_now()
    expire_at = now + timedelta(minutes=expiry_min)

    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        cfg = await session.get(OrangeAdminConfig, config_id)
        if not cfg:
            cfg = OrangeAdminConfig(id=config_id)
            session.add(cfg)

        cfg.server_name = parsed.get("server_name")
        cfg.host = parsed.get("host")
        cfg.path = parsed.get("path")
        cfg.expiry_minutes = expiry_min
        cfg.expire_at = expire_at
        cfg.is_active = True
        cfg.updated_at = now

        await session.commit()

    await update.effective_message.reply_text(
        f"✅ Config Orange #{config_id} enregistrée :\n"
        f"• serverName : {parsed.get('server_name') or '(défaut)'}\n"
        f"• Host       : {parsed.get('host') or '(défaut)'}\n"
        f"• path       : {parsed.get('path') or '(défaut)'}\n"
        f"• expire     : dans {expiry_min} min ({expire_at.strftime('%H:%M:%S UTC')})"
    )


async def listorange(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/listorange : liste les configs injectées par admin."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("⛔ Réservé aux administrateurs.")
        return

    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        rows = list(
            (
                await session.scalars(
                    select(OrangeAdminConfig).order_by(OrangeAdminConfig.id)
                )
            ).all()
        )

    if not rows:
        await update.effective_message.reply_text(
            "Aucune config admin Orange enregistrée. "
            "Utilisez /addorange id=1 serverName=… Host=…"
        )
        return

    now = _utc_now()
    lines = ["📋 <b>Configs Orange Admin :</b>\n"]
    for r in rows:
        exp = _as_utc(r.expire_at)
        active = r.is_active and (exp is None or exp > now)
        status = "🟢 ACTIVE" if active else "🔴 EXPIRÉE/INACTIVE"
        exp_str = exp.strftime("%Y-%m-%d %H:%M UTC") if exp else "infinie"
        lines.append(
            f"• <b>#{r.id}</b> [{status}]\n"
            f"  serverName: <code>{r.server_name or '(défaut)'}</code>\n"
            f"  Host: <code>{r.host or '(défaut)'}</code>\n"
            f"  path: <code>{r.path or '(défaut)'}</code>\n"
            f"  expire: {exp_str}"
        )

    await update.effective_message.reply_text("\n\n".join(lines), parse_mode="HTML")


async def delorange(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/delorange <id> : supprime une config admin."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("⛔ Réservé aux administrateurs.")
        return

    text_msg = update.effective_message.text or ""
    parts = text_msg.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await update.effective_message.reply_text("Usage : /delorange <id>")
        return

    cfg_id = int(parts[1])
    sf = context.application.bot_data["session_factory"]
    async with sf() as session:
        cfg = await session.get(OrangeAdminConfig, cfg_id)
        if not cfg:
            await update.effective_message.reply_text(f"Config #{cfg_id} introuvable.")
            return
        await session.delete(cfg)
        await session.commit()

    await update.effective_message.reply_text(f"✅ Config Orange #{cfg_id} supprimée.")


# ---------------------------------------------------------------------------
# Admin : gestion des canaux de scraping Orange (/addlist, /dellist, /listscrape)
# ---------------------------------------------------------------------------

def parse_scrape_args(text_or_args: str | list[str]) -> tuple[str, int]:
    """Extrait le username du canal (sans @, sans URL) et le mode (1 ou 2)."""
    if isinstance(text_or_args, str):
        tokens = text_or_args.strip().split()
    else:
        tokens = list(text_or_args or [])
    if not tokens:
        return "", 1
    raw = tokens[0].strip().rstrip("/")
    match = re.search(r"(?:https?://)?(?:t\.me|telegram\.me)/(?:s/)?([A-Za-z0-9_]+)", raw, re.I)
    username = match.group(1) if match else raw.lstrip("@").strip()
    mode = 1
    for t in tokens[1:]:
        clean = t.strip().lower()
        if clean in ("2", "mode=2", "m=2", "mode:2"):
            mode = 2
            break
        elif clean in ("1", "mode=1", "m=1", "mode:1"):
            mode = 1
            break
        elif clean.startswith("mode=") and clean.split("=", 1)[1].isdigit():
            mode = int(clean.split("=", 1)[1])
            break
    if mode not in (1, 2):
        mode = 1
    return username, mode


async def addlist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/addlist @channel [mode=1|2] : ajoute ou met à jour un canal pour le scraper Orange."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("⛔ Réservé aux administrateurs.")
        return

    msg = update.effective_message
    if msg is None:
        return

    args = list(context.args or [])
    if not args:
        text_cmd = msg.text or ""
        parts = text_cmd.split(None, 1)
        args = parts[1].split() if len(parts) > 1 else []

    username, mode = parse_scrape_args(args)
    if not username:
        await msg.reply_text(
            "Usage : /addlist @canal [mode=1|2]\n\n"
            "• mode=1 : Followdeh (défaut, aperçu web classique)\n"
            "• mode=2 : telegramdownload.org (contournement ban aperçu web)\n\n"
            "Exemples :\n"
            "/addlist @Fahad1975A\n"
            "/addlist @KingsNet_Free mode=2\n"
            "/addlist @KingsNet_Free 2"
        )
        return

    if not re.fullmatch(r"[A-Za-z0-9_]{1,128}", username):
        await msg.reply_text("❌ Nom de canal invalide : utilisez des caractères alphanumériques (ex: @nom_canal).")
        return

    mode_label = "Mode 2 (telegramdownload.org)" if mode == 2 else "Mode 1 (Followdeh)"
    sf = context.application.bot_data["session_factory"]
    uid = update.effective_user.id if update.effective_user else None

    try:
        async with sf() as session:
            existing = await session.scalar(
                select(ScrapeChannel).where(func.lower(ScrapeChannel.username) == username.lower())
            )
            if existing:
                existing.is_active = True
                existing.mode = mode
                if uid:
                    existing.added_by = uid
                await session.commit()
                await msg.reply_text(
                    f"✅ Canal @{existing.username} réactivé et configuré en {mode_label}."
                )
                return

            sc = ScrapeChannel(
                username=username,
                is_active=True,
                mode=mode,
                added_by=uid,
            )
            session.add(sc)
            await session.commit()

        await msg.reply_text(
            f"✅ Canal @{username} ajouté à la liste de scraping Orange ({mode_label})."
        )
    except Exception as exc:
        log.exception("Erreur addlist")
        await msg.reply_text(
            f"⚠️ Erreur BDD dans /addlist : {exc}\n\n"
            "Si l'erreur mentionne la colonne mode, exécutez dans le SQL Editor de Supabase :\n"
            "ALTER TABLE scrape_channels ADD COLUMN IF NOT EXISTS mode INT NOT NULL DEFAULT 1;"
        )


async def dellist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/dellist @channel : désactive un canal de scraping."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("⛔ Réservé aux administrateurs.")
        return

    msg = update.effective_message
    if msg is None:
        return

    args = list(context.args or [])
    if not args:
        text_cmd = msg.text or ""
        parts = text_cmd.split()
        args = parts[1:] if len(parts) > 1 else []

    username, _ = parse_scrape_args(args)
    if not username:
        await msg.reply_text("Usage : /dellist @channel")
        return

    sf = context.application.bot_data["session_factory"]
    try:
        async with sf() as session:
            sc = await session.scalar(
                select(ScrapeChannel).where(func.lower(ScrapeChannel.username) == username.lower())
            )
            if not sc:
                await msg.reply_text(f"Canal @{username} introuvable en base.")
                return
            sc.is_active = False
            await session.commit()

        await msg.reply_text(f"🗑 Canal @{sc.username} désactivé du scraping Orange.")
    except Exception as exc:
        log.exception("Erreur dellist")
        await msg.reply_text(f"⚠️ Erreur /dellist : {exc}")


async def listscrape(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/listscrape : liste les canaux surveillés pour Orange."""
    if not is_admin(update, context):
        await update.effective_message.reply_text("⛔ Réservé aux administrateurs.")
        return

    msg = update.effective_message
    if msg is None:
        return

    sf = context.application.bot_data["session_factory"]
    try:
        async with sf() as session:
            rows = list(
                (
                    await session.scalars(
                        select(ScrapeChannel).order_by(
                            ScrapeChannel.created_at.desc().nullslast(),
                            ScrapeChannel.username,
                        )
                    )
                ).all()
            )

        if not rows:
            await msg.reply_text("Aucun canal de scraping enregistré.")
            return

        lines = ["📡 <b>Canaux de scraping Orange :</b>\n"]
        for r in rows:
            status = "🟢" if r.is_active else "⚪ (inactif)"
            mode_val = getattr(r, "mode", 1) or 1
            mode_str = "Mode 2" if mode_val == 2 else "Mode 1"
            downloader = "telegramdownload.org" if mode_val == 2 else "Followdeh"
            lines.append(f"• {status} @{r.username} — <b>{mode_str}</b> ({downloader})")
        lines.append("\nAjouter : <code>/addlist @canal [mode=1|2]</code>\nRetirer : <code>/dellist @canal</code>")
        await msg.reply_text("\n".join(lines), parse_mode="HTML")
    except Exception as exc:
        log.exception("Erreur listscrape")
        await msg.reply_text(f"⚠️ Erreur /listscrape : {exc}")


# ---------------------------------------------------------------------------
# Distribution utilisateur : clic sur "ORANGE ILLIMITE RAPIDE"
# ---------------------------------------------------------------------------

async def _notify_admins_generation(
    context: ContextTypes.DEFAULT_TYPE, summary: dict, template_doc: dict
) -> None:
    """Envoie aux admins le résumé de la génération Orange et le template modifié en pièce jointe."""
    settings = context.application.bot_data.get("settings")
    if not settings or not settings.admin_id_set:
        return

    exp_str = (
        summary.get("expire_at").strftime("%Y-%m-%d %H:%M UTC")
        if summary.get("expire_at")
        else "inconnue"
    )
    admin_caption = (
        "🍊 <b>ORANGE ILLIMITÉ RAPIDE généré</b>\n\n"
        f"• Utilisateur : {summary.get('user_id')}\n"
        f"• Source      : {summary.get('source')} (#{summary.get('config_id')})\n"
        f"• serverName  : <code>{summary.get('server_name')}</code>\n"
        f"• Host        : <code>{summary.get('host')}</code>\n"
        f"• path        : <code>{summary.get('path')}</code>\n"
        f"• Expiration  : {exp_str}\n"
        f"• Taille doc  : {len(summary.get('content') or '')} octets"
    )

    doc_bytes = json.dumps(template_doc, indent=2, ensure_ascii=False).encode("utf-8")
    doc_file = BytesIO(doc_bytes)
    doc_file.name = f"template_orange_{summary.get('config_id')}.json"

    for admin_id in settings.admin_id_set:
        try:
            doc_file.seek(0)
            await context.bot.send_document(
                chat_id=admin_id,
                document=doc_file,
                filename=doc_file.name,
                caption=admin_caption,
                parse_mode="HTML",
            )
        except Exception as e:
            log.warning("Impossible d'envoyer le doc admin à %s: %s", admin_id, e)


async def on_orange_illimite(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Affiche la liste des serveurs disponibles avec boutons :
    [Srv-12 | 185 min] [Srv-15 | 220 min]
    Le quota n'est pas débité à cette étape (uniquement lors de la sélection du serveur).
    """
    msg = update.effective_message
    user = update.effective_user
    if user is None or msg is None:
        return

    sf = context.application.bot_data["session_factory"]
    settings = context.application.bot_data["settings"]
    now_aware = _utc_now()
    now_naive = now_aware.replace(tzinfo=None)

    try:
        async with sf() as session:
            status = await orange_quota.get_status(session, user.id, settings.admin_id_set)
            if not status.allowed:
                await msg.reply_text(await orange_quota.format_block_msg(session, status))
                return

            rows = list((await session.scalars(
                select(OrangeFile).where(OrangeFile.file_type == "orange").where(
                    or_(
                        OrangeFile.expire_at > now_naive,
                        and_(
                            OrangeFile.expire_at.is_(None),
                            OrangeFile.created_at > now_naive - ORANGE_MAX_AGE
                        )
                    )
                ).order_by(OrangeFile.expire_at.desc().nullslast(), OrangeFile.created_at.desc())
            )).all())

            default_template = (
                "{count} serveur(s) Orange disponible(s). Veuillez en sélectionner un :\n\n"
                "Note : si le fichier ne fonctionne pas correctement, régénérez-en un autre."
            )
            template = (await get_setting(session, "orange_server_select_msg")) or default_template
            prefix = (await get_setting(session, "orange_server_prefix")) or "Srv-"

        valid = [row for row in rows if server_available(row, now_aware)]
        if not valid:
            await msg.reply_text(ORANGE_EMPTY_MSG)
            return

        for offset in range(0, len(valid), 80):
            await msg.reply_text(
                template.replace("{count}", str(len(valid))),
                reply_markup=build_server_selection_keyboard(valid[offset:offset + 80], now_aware, prefix),
                parse_mode=None,
            )
    except Exception as exc:
        log.exception("Erreur on_orange_illimite")
        await msg.reply_text(f"⚠️ Erreur Orange : {exc}")


async def on_orange_select_server(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Callback appelé lors du clic sur un bouton serveur : orange_srv:<id>."""
    q = update.callback_query
    user = update.effective_user
    if q is None or q.message is None or user is None or not q.data:
        return
    await q.answer()
    match = re.fullmatch(r"orange_srv:(\d+)", q.data)
    if match is None:
        return
    sf = context.application.bot_data["session_factory"]
    settings = context.application.bot_data["settings"]
    async with sf() as session:
        await session.execute(text("SELECT pg_advisory_xact_lock(:uid)"), {"uid": user.id})
        status = await orange_quota.get_status(session, user.id, settings.admin_id_set)
        if not status.allowed:
            await q.message.reply_text(await orange_quota.format_block_msg(session, status))
            return
        row = await session.get(OrangeFile, int(match.group(1)))
        if not server_available(row, _utc_now()):
            await q.message.reply_text(
                "Ce serveur a expiré ou n’est plus disponible. "
                "Relancez ORANGE ILLIMITE RAPIDE pour actualiser la liste."
            )
            return
        await orange_quota.record_use(session, user.id, "scrape")
        after = await orange_quota.get_status(session, user.id, settings.admin_id_set)
        remaining = await orange_quota.format_remaining_msg(session, after)
        name = (row.filename or f"orange_{row.post_id}.dark") if is_admin(update, context) else ORANGE_PUBLIC_NAME
        prefix = await get_setting(session, "orange_server_prefix") or "Srv-"
        bio = BytesIO((row.content or "").encode("utf-8"))
        bio.name = name
        await q.message.reply_document(
            document=bio, filename=name,
            caption=f"🍊 {ORANGE_BTN_TEXT} ({prefix}{row.id})\n\n{remaining}"[:1024],
            parse_mode=None,
        )
        await session.commit()


async def on_orange_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if q is None or not q.data:
        return
    if q.data == ORANGE_CALLBACK:
        await on_orange_illimite(update, context)
    elif q.data.startswith("orange_srv:"):
        await on_orange_select_server(update, context)


# ---------------------------------------------------------------------------
# Helpers utilisés par handlers.py (ReplyKeyboard / texte)
# ---------------------------------------------------------------------------

def is_orange_button_text(text: str | None) -> bool:
    """True si le texte correspond au bouton ORANGE ILLIMITE RAPIDE (ReplyKeyboard ou inline)."""
    if not text:
        return False
    t = text.strip().upper()
    return (
        "ORANGE ILLIMITE" in t
        or t == ORANGE_BTN_TEXT.upper()
        or t.replace(" ", "") == ORANGE_BTN_TEXT.upper().replace(" ", "")
    )


async def deliver_orange_file(message, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Même logique que le callback (quota + template admin + scrape), pour le texte clavier."""

    class _FakeUpdate:
        def __init__(self, msg):
            self.callback_query = None
            self.effective_message = msg
            self.effective_user = getattr(msg, "from_user", None)

    await on_orange_illimite(_FakeUpdate(message), context)
