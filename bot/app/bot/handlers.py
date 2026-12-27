from __future__ import annotations

import datetime as _dt
import html
import logging
import traceback
from telegram import InputFile, ReplyKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes
from sqlalchemy import select

from app.db.models import User
from app.services.accounts import AccountService, country_abbr
from app.services.expiry import expiry_from_days, utc_datetime
from app.services.fields import GenerationFields
from app.services.history import record_failure, record_success
from app.services.params import ParamsError, ParamsService
from app.services.ssh_accounts import SSHAccountService
from app.services.bot_settings import format_ux, get_int_setting, get_public_text, get_setting
from app.services.channels import (
    check_subscriptions,
    format_missing_message,
    format_trial_nudge,
    channel_join_keyboard,
)
from app.services.viral_share import VIRAL_CTA, share_keyboard
from app.bot.texts_start_cgu import START_TEXT, CGU_TEXT
from app.services.activity_log import log_from_update
from .dev import handle_wizard
from .reply import send_text
from .ui import choices_keyboard, is_orange2_button_text, vpn_keyboard, vpn_type_from_text
from app.bot.orange import deliver_orange_file, is_orange_button_text

log = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Accueil + mode d'emploi. Génération via /gen."""
    context.user_data.clear()
    sf = context.application.bot_data["session_factory"]
    try:
        await log_from_update(sf, update, "command_start", {})
    except Exception:
        pass
    text = START_TEXT
    try:
        async with sf() as session:
            description = await get_public_text(session)
        if description and description.strip():
            text = f"{text}\n\n{description.strip()}"
    except Exception:
        pass
    await send_text(
        update.effective_message,
        text,
        session_factory=sf,
    )


async def gen_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Démarre le parcours de génération."""
    context.user_data.clear()
    sf = context.application.bot_data["session_factory"]
    try:
        await log_from_update(sf, update, "command_gen", {})
    except Exception:
        pass
    keyboard = ReplyKeyboardMarkup(vpn_keyboard(), resize_keyboard=True)
    await send_text(
        update.effective_message,
        "Choisissez le type de fichier VPN à générer :",
        session_factory=sf,
        reply_markup=keyboard,
    )


async def cgu_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    sf = context.application.bot_data["session_factory"]
    try:
        await log_from_update(sf, update, "command_cgu", {})
    except Exception:
        pass
    body = CGU_TEXT
    msg = update.effective_message
    max_len = 3500
    while body:
        chunk, body = body[:max_len], body[max_len:]
        await send_text(msg, chunk, session_factory=sf)



async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    await send_text(update.effective_message, "Parcours annulé. Utilisez /start pour recommencer.", session_factory=context.application.bot_data["session_factory"])


async def _ask_country(message, params: ParamsService) -> None:
    countries = params.countries()
    await message.reply_text(
        "Choisissez le pays :",
        reply_markup=ReplyKeyboardMarkup(choices_keyboard(countries), resize_keyboard=True, one_time_keyboard=True),
    )


async def _ask_network(message, params: ParamsService, country: str) -> None:
    networks = params.networks(country)
    if not networks:
        await message.reply_text("Aucun réseau disponible pour ce pays. Utilisez /start pour recommencer.")
        return
    await message.reply_text(
        f"Pays sélectionné : {country}\nChoisissez le réseau :",
        reply_markup=ReplyKeyboardMarkup(choices_keyboard(networks), resize_keyboard=True, one_time_keyboard=True),
    )


async def _admin_log(message, text: str) -> None:
    """Envoie un log admin verbeux (tronqué si nécessaire pour Telegram)."""
    chunk = text if len(text) <= 3500 else text[:3400] + "\n… [tronqué]"
    try:
        await message.reply_text(f"🧾 ADMIN LOG\n{chunk}")
    except Exception:
        log.exception("Échec envoi log admin")


async def generate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    user = update.effective_user
    text = (message.text or "").strip()
    services = context.application.bot_data
    params: ParamsService = services["params"]
    state = context.user_data
    settings = services["settings"]
    is_admin = bool(user and user.id in settings.admin_id_set)

    # Wizards dev (addpayload, etc.)
    if state.get("wizard"):
        if await handle_wizard(update, context):
            return

    # Orange Illimité 4 jours (Orange2) — avant l'ancien Orange rapide
    if is_orange2_button_text(text):
        from app.bot.orange2_flow import on_menu as orange2_on_menu
        await orange2_on_menu(update, context)
        return

    # Bouton ReplyKeyboard Orange rapide (legacy)
    if is_orange_button_text(text):
        await deliver_orange_file(message, context)
        return

    selected_vpn = state.get("vpn_type")
    if selected_vpn is None:
        vpn_type = vpn_type_from_text(text)
        if vpn_type is None:
            await message.reply_text("Utilisez /start puis choisissez EHI, Dark Tunnel, NetMod ou HA Tunnel.")
            return
        state["vpn_type"] = vpn_type
        await message.reply_text(f"✅ Format : {text}\nÉtape 2/3 — choisissez le pays.")
        await _ask_country(message, params)
        return

    if state.get("country") is None:
        if text not in params.countries():
            await message.reply_text("Pays invalide. Choisissez un pays dans le clavier ou utilisez /start.")
            return
        state["country"] = text
        await _ask_network(message, params, text)
        return

    country = state["country"]
    if state.get("network") is None:
        if text not in params.networks(country):
            await message.reply_text("Réseau invalide pour ce pays. Choisissez une valeur du clavier.")
            return
        state["network"] = text

    network = state["network"]
    session_factory = services["session_factory"]

    # Vérification abonnements canaux (5 générations d'essai puis obligation)
    channel_check = None
    if user.id not in settings.admin_id_set:
        async with session_factory() as session:
            channel_check = await check_subscriptions(context.bot, session, user.id)
        if not channel_check.ok:
            kb = channel_join_keyboard(channel_check.missing)
            await send_text(
                message,
                format_missing_message(channel_check.missing),
                session_factory=session_factory,
                reply_markup=kb,
            )
            return

    await message.reply_text("✅ Sélection terminée (3/3).\n⏳ Génération en cours, patientez…")
    generator = services["generator"]
    ssh_service: SSHAccountService = services["ssh_service"]
    artifact = None
    account = None
    is_premium = False
    plan = "free"
    selected = {}
    quota_remaining_after = None
    stage = "initialisation"

    try:
        stage = "verification_utilisateur_et_quota"
        accounts = AccountService()
        async with session_factory() as session:
            existing_user = await session.scalar(select(User).where(User.telegram_id == user.id))
            if existing_user is None:
                existing_user = User(telegram_id=user.id, username=user.username, daily_quota=settings.default_daily_quota)
                session.add(existing_user)
                await session.flush()
            else:
                existing_user.username = user.username

            if existing_user.is_banned:
                await message.reply_text("Votre compte est banni. Contactez l'administrateur.")
                return

            from app.services import classic_policy as cp
            if await accounts.is_premium_plus(session, user.id):
                plan = cp.PLAN_PLUS
            elif await accounts.is_premium(session, user.id):
                plan = cp.PLAN_PREMIUM
            else:
                plan = cp.PLAN_FREE
            is_premium = plan != cp.PLAN_FREE
            qkey, dkey = cp.QUOTA_KEYS[plan], cp.DAYS_KEYS[plan]
            file_days = cp.parse_days(await get_setting(session, dkey), cp.DEFAULTS[dkey])
            quota_limit = cp.parse_quota(await get_setting(session, qkey), cp.DEFAULTS[qkey])
            quota_remaining_after = None

            if user.id not in settings.admin_id_set:
                decision = await services["quota"].consume_weekly(session, user.id, quota_limit, days=cp.WINDOW_DAYS)
                if not decision.allowed:
                    block = await format_ux(session, "premium_block")
                    await send_text(message, block, session_factory=session_factory, html=True)
                    await session.rollback()
                    return
                quota_remaining_after = None if quota_limit is None else decision.remaining

            stage = "selection_parametres"
            selected = params.select_auto(country, network, premium=is_premium, file_days=file_days)

            # Priorité params dev si le user est développeur
            dev_acc = await accounts.is_dev(session, user.id)
            if dev_acc:
                dp = await accounts.pick_dev_payload(session, user.id, country, network, is_premium)
                if dp:
                    selected["payload"] = dp.payload
                    selected["payload_id"] = f"DEV-{dp.id}"
                    selected["quantite_mo"] = dp.quantite_mo
                ds = await accounts.pick_dev_sni(session, user.id, country, network)
                if ds:
                    selected["sni"] = ds.sni
                    selected["sni_id"] = f"DEV-{ds.id}"
                dm = await accounts.pick_dev_message(session, user.id)
                if dm:
                    selected["message"] = dm.message
                    selected["message_id"] = f"DEV-{dm.id}"

            # Message embarqué dans le fichier (/filemess) prioritaire si défini.
            # Le bloc Contact générique (footer) n'est plus fusionné.
            file_msg = (await get_setting(session, "file_message") or "").strip()
            if file_msg:
                selected["message"] = file_msg
            # Fichiers gratuits : message promotionnel coloré (jamais pour SocksIP)
            if (await get_setting(session, "free_watermark_enabled") or cp.DEFAULTS["free_watermark_enabled"]) != "0":
                admin_contact = (await get_setting(session, "orange2_admin_username") or "@vpn_files_generator").strip()
                if not admin_contact.startswith("@"):
                    admin_contact = "@" + admin_contact
                wm = cp.build_watermark(
                    await get_setting(session, "free_watermark"),
                    bot_username=context.bot.username,
                    admin_contact=admin_contact,
                )
                selected["message"] = cp.apply_watermark(selected_vpn, plan, selected.get("message", ""), wm)
            if is_admin:
                await _admin_log(
                    message,
                    f"stage={stage}\npays={country}\nreseau={network}\npremium={is_premium}\n"
                    f"payload_id={selected.get('payload_id')}\nsni_id={selected.get('sni_id')}\n"
                    f"duree_jours={selected.get('duree_jours')}\nquantite_mo={selected.get('quantite_mo')}\n"
                    f"payload_len={len(selected.get('payload') or '')}\nsni={selected.get('sni')!r}",
                )

            stage = "recuperation_compte_ssh"
            ssh_info = None
            if dev_acc:
                dssh = await accounts.pick_dev_ssh(session, user.id)
                if dssh:
                    ssh_info = {
                        "host": dssh.host,
                        "ssh_port": dssh.ssh_port,
                        "ssh_ssl_port": dssh.ssh_ssl_port,
                        "ssh_username": dssh.username,
                        "ssh_password": dssh.password,
                    }
            zivpn_udp_row = None
            socksip_udp_row = None
            zmode = ""
            smode = ""
            if selected_vpn == "zivpn":
                zmode = generator.zivpn_mode(country, network)
            if selected_vpn == "socksip":
                smode = generator.socksip_mode(country, network)

            if zmode == "udp":
                from app.services.zivpn_udp_accounts import ZivpnUdpAccountService
                zivpn_udp_row = await ZivpnUdpAccountService().pick(session)
                ssh_info = {
                    "host": zivpn_udp_row.server_ip,
                    "ssh_port": "1-65535",
                    "ssh_ssl_port": "1-65535",
                    "ssh_username": zivpn_udp_row.username,
                    "ssh_password": zivpn_udp_row.password,
                }
                account = None
            elif smode == "udp":
                # SocksIP Camtel/Moov/Vodafone → comptes UDP Request (table udp_accounts)
                from app.services.udp_accounts import UdpAccountService
                socksip_udp_row = await UdpAccountService().pick(session)
                # remotePortUDP exige un int pur (pas "1-65535")
                raw_p = str(getattr(socksip_udp_row, "udp_port", None) or "1").strip()
                port_ok = raw_p if raw_p.isdigit() else "1"
                ssh_info = {
                    "host": socksip_udp_row.server_ip,
                    "ssh_port": port_ok,
                    "ssh_ssl_port": port_ok,
                    "ssh_username": socksip_udp_row.username,
                    "ssh_password": socksip_udp_row.password,
                }
                account = None
            elif ssh_info is None:
                account = await ssh_service.get_or_create_for_tier(session, premium=is_premium)
                ssh_info = {
                    "host": account.host,
                    "ssh_port": account.ssh_port,
                    "ssh_ssl_port": account.ssh_ssl_port,
                    "ssh_username": account.username,
                    "ssh_password": ssh_service.reveal_password(account),
                }
            else:
                account = None

            if is_admin:
                await _admin_log(
                    message,
                    f"stage={stage}\nSSH host={ssh_info['host']} port={ssh_info['ssh_port']}/{ssh_info['ssh_ssl_port']} "
                    f"user={ssh_info['ssh_username']}",
                )

            stage = "preparation_champs_generation"
            expiry_timestamp = expiry_from_days(selected["duree_jours"])
            if plan == cp.PLAN_PLUS:
                src = account or zivpn_udp_row or socksip_udp_row
                max_h = cp.parse_days(await get_setting(session, "classic_plus_max_hours"), cp.DEFAULTS["classic_plus_max_hours"])
                expiry_timestamp = cp.plus_expiry(
                    _dt.datetime.now(_dt.timezone.utc),
                    getattr(src, "expires_at", None), max_h, file_days,
                )
                selected["duree_jours"] = round((expiry_timestamp - _dt.datetime.now(_dt.timezone.utc).timestamp()) / 86400, 1)
            fields = GenerationFields.from_ssh_account(
                ssh_info,
                payload=selected["payload"],
                sni=selected["sni"],
                message=selected["message"],
                expiry_timestamp=expiry_timestamp,
            )
            fields.zivpn_mode = zmode
            fields.socksip_mode = smode
            cc = country_abbr(country)
            filename = f"{cc}_{selected_vpn}_{selected['payload_id']}_{selected['sni_id']}_{selected['duree_id']}_{user.id}"
            if is_admin:
                await _admin_log(
                    message,
                    f"stage={stage}\nfilename={filename}\n"
                    f"template={services['templates'][selected_vpn]}\n"
                    f"fields host={fields.ssh_host} port={fields.ssh_port} "
                    f"ssl={fields.ssh_ssl_port} user={fields.ssh_username} "
                    f"expiry={fields.expiry_timestamp}",
                )

            stage = "template_modifie_puis_chiffrement"
            # Logs synchrones collectés, puis poussés en temps réel pour admin
            live_buffer: list[str] = []

            def _sync_log(msg: str) -> None:
                live_buffer.append(msg)
                log.info("GEN %s", msg)

            if is_admin:
                await _admin_log(message, "stage=debut_generation — flux: template → modify → encrypt")

            artifact = generator.generate(
                selected_vpn,
                services["templates"][selected_vpn],
                fields,
                filename,
                log=_sync_log,
            )

            if is_admin and artifact.logs:
                # Envoi des logs de génération (par paquets)
                buf = ""
                for line in artifact.logs:
                    if len(buf) + len(line) + 1 > 3200:
                        await _admin_log(message, buf)
                        buf = ""
                    buf += line + "\n"
                if buf.strip():
                    await _admin_log(message, buf)

            # Envoi du template modifié aux admins
            if is_admin and artifact.modified_template_path and artifact.modified_template_path.is_file():
                try:
                    tpl_bytes = artifact.modified_template_path.read_bytes()
                    await message.reply_document(
                        InputFile(tpl_bytes, filename=artifact.modified_template_path.name),
                        caption="📄 Template modifié (avant chiffrement) — ADMIN ONLY",
                    )
                except Exception:
                    log.exception("Échec envoi template modifié admin")

            stage = "enregistrement_succes_db"
            if zivpn_udp_row is not None:
                from app.services.zivpn_udp_accounts import ZivpnUdpAccountService
                await ZivpnUdpAccountService().mark_used(session, zivpn_udp_row)
            elif socksip_udp_row is not None:
                from app.services.udp_accounts import UdpAccountService
                await UdpAccountService().mark_used(session, socksip_udp_row)
            elif account is not None:
                await ssh_service.mark_used(session, account)
            await record_success(session, user.id, artifact, utc_datetime(expiry_timestamp))
            await session.commit()

        stage = "envoi_document_telegram"
        file_bytes = artifact.path.read_bytes()
        await message.reply_document(InputFile(file_bytes, filename=artifact.path.name))
        tier = {"premiumplus": "PREMIUM PLUS", "premium": "PREMIUM"}.get(plan, "GRATUIT")
        lines = [
            f"✅ Génération réussie ({tier})",
            f"📍 {country} / {network}",
            f"⏱ Valable {selected.get('duree_jours', '?')} jour(s)",
        ]
        if quota_remaining_after is not None:
            lines.append(f"📊 Fichiers restants cette semaine : {quota_remaining_after}")
        await send_text(message, "\n".join(lines), session_factory=session_factory)
        if not is_premium and user.id not in settings.admin_id_set:
            async with session_factory() as session:
                invite = await format_ux(session, "premium_invite")
            if invite.strip():
                await send_text(message, invite, session_factory=session_factory, html=True)
            if channel_check is not None and channel_check.trial_mode and channel_check.missing:
                try:
                    kb = channel_join_keyboard(channel_check.missing)
                    await message.reply_text(format_trial_nudge(channel_check), reply_markup=kb)
                except Exception:
                    log.exception("trial nudge failed")
            try:
                await message.reply_text(VIRAL_CTA, reply_markup=share_keyboard())
            except Exception:
                log.exception("viral share failed")
        if is_admin:
            await _admin_log(
                message,
                f"stage=OK size={artifact.size} sha256={artifact.sha256} path={artifact.path.name}",
            )

    except ParamsError as exc:
        await message.reply_text(f"Paramètres indisponibles : {exc}")
    except Exception as exc:
        log.exception("Échec génération vpn stage=%s user=%s", stage, user.id if user else 0)
        try:
            async with session_factory() as failed_session:
                await record_failure(failed_session, user.id if user else 0, selected_vpn, f"[{stage}] {str(exc)}")
                await failed_session.commit()
        except Exception:
            pass

        if is_admin:
            acc_info = (
                f"ID={account.id}, Host={account.host}, Provider={account.provider}"
                if account
                else "Aucun compte sélectionné"
            )
            tb = traceback.format_exc()
            err_msg = (
                f"🚨 <b>ÉCHEC DE GÉNÉRATION (DEBUG ADMIN)</b>\n"
                f"<b>Étape en échec :</b> <code>{html.escape(stage)}</code>\n"
                f"<b>Format :</b> <code>{html.escape(str(selected_vpn))}</code>\n"
                f"<b>Compte SSH :</b> <code>{html.escape(acc_info)}</code>\n"
                f"<b>Exception :</b> <code>{html.escape(f'{type(exc).__name__}: {exc}')}</code>\n\n"
                f"<b>Traceback :</b>\n<pre>{html.escape(tb[-1200:])}</pre>"
            )
            await message.reply_html(err_msg)
        else:
            await message.reply_text(
                "La génération a échoué. Vérifiez qu’un compte SSH actif est disponible, puis réessayez."
            )
    finally:
        if artifact is not None:
            if artifact.path.exists():
                try:
                    artifact.path.unlink()
                except OSError:
                    pass
            if artifact.modified_template_path and artifact.modified_template_path.exists():
                try:
                    artifact.modified_template_path.unlink()
                except OSError:
                    pass
        state.clear()
