from __future__ import annotations

from telegram import ReplyKeyboardMarkup, Update
from telegram.ext import ContextTypes
from sqlalchemy import select

from app.db.models import DevConfigMessage, DevPayload, DevSni, DevSshAccount
from app.services.accounts import AccountService, parse_date_dmy, parse_ssh_line
from app.services.params import ParamsService
from .ui import choices_keyboard


async def _require_dev(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    if not user:
        return False
    settings = context.application.bot_data["settings"]
    if user.id in settings.admin_id_set:
        return True
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        ok = await accounts.is_dev(session, user.id)
    if not ok:
        await update.effective_message.reply_text(
            "Compte développeur requis.\nAide : /helpdev"
        )
    return bool(ok)


async def dev_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    accounts = AccountService()
    async with context.application.bot_data["session_factory"]() as session:
        chats = await accounts.list_chats(session, update.effective_user.id)
    chat_txt = ", ".join(str(c) for c in chats) if chats else "(aucun)"
    await update.effective_message.reply_text(
        "Menu développeur\n\n"
        f"Chats liés : {chat_txt}\n\n"
        "Payloads : /addpayload /listpayload /delpayload\n"
        "SNI : /addsni /listsni /delsni\n"
        "SSH : /addssh /listssh /delssh\n"
        "Messages : /setcongmess /showcongmess /delcongmess\n\n"
        "Aides : /helppayload /helpsni /helpssh /helpcongmess /helpdev\n"
        "Génération privée : /start (vos params prioritaires)"
    )


# ---- payloads ----
async def addpayload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    params: ParamsService = context.application.bot_data["params"]
    context.user_data.clear()
    context.user_data["wizard"] = "addpayload"
    context.user_data["wiz_step"] = "country"
    countries = params.countries()
    await update.effective_message.reply_text(
        "Ajout payload — choisissez le pays :\n"
        "(Pour quantite_mo : 0 = illimité)\nAide : /helppayload",
        reply_markup=ReplyKeyboardMarkup(choices_keyboard(countries), resize_keyboard=True, one_time_keyboard=True),
    )


async def listpayload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    async with context.application.bot_data["session_factory"]() as session:
        rows = list(
            (await session.execute(
                select(DevPayload).where(DevPayload.telegram_id == update.effective_user.id).order_by(DevPayload.id.desc())
            )).scalars().all()
        )
    if not rows:
        await update.effective_message.reply_text("Aucun payload.\n/addpayload pour en ajouter.")
        return
    lines = [f"#{r.id} | {r.pays}/{r.reseau} | {r.quantite_mo}Mo | {r.payload[:40]}..." for r in rows[:40]]
    await update.effective_message.reply_text("\n".join(lines))


async def delpayload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Utilisation : /delpayload <id>\nAide : /helppayload")
        return
    pid = int(context.args[0])
    async with context.application.bot_data["session_factory"]() as session:
        row = await session.get(DevPayload, pid)
        if row is None or row.telegram_id != update.effective_user.id:
            await update.effective_message.reply_text("Payload introuvable.")
            return
        await session.delete(row)
        await session.commit()
    await update.effective_message.reply_text(f"Payload #{pid} supprimé.")


# ---- sni ----
async def addsni(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    params: ParamsService = context.application.bot_data["params"]
    context.user_data.clear()
    context.user_data["wizard"] = "addsni"
    context.user_data["wiz_step"] = "country"
    countries = params.countries()
    await update.effective_message.reply_text(
        "Ajout SNI — choisissez le pays :\nAide : /helpsni",
        reply_markup=ReplyKeyboardMarkup(choices_keyboard(countries), resize_keyboard=True, one_time_keyboard=True),
    )


async def listsni(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    async with context.application.bot_data["session_factory"]() as session:
        rows = list(
            (await session.execute(
                select(DevSni).where(DevSni.telegram_id == update.effective_user.id).order_by(DevSni.id.desc())
            )).scalars().all()
        )
    if not rows:
        await update.effective_message.reply_text("Aucun SNI.\n/addsni pour en ajouter.")
        return
    lines = [f"#{r.id} | {r.pays}/{r.reseau} | {r.sni}" for r in rows[:40]]
    await update.effective_message.reply_text("\n".join(lines))


async def delsni(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Utilisation : /delsni <id>\nAide : /helpsni")
        return
    sid = int(context.args[0])
    async with context.application.bot_data["session_factory"]() as session:
        row = await session.get(DevSni, sid)
        if row is None or row.telegram_id != update.effective_user.id:
            await update.effective_message.reply_text("SNI introuvable.")
            return
        await session.delete(row)
        await session.commit()
    await update.effective_message.reply_text(f"SNI #{sid} supprimé.")


# ---- ssh ----
async def addssh(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    context.user_data.clear()
    context.user_data["wizard"] = "addssh"
    context.user_data["wiz_step"] = "line"
    await update.effective_message.reply_text(
        "Ajout SSH — envoyez :\n"
        "ip:port@username:password\n"
        "Exemple : 1.2.3.4:22@root:secret\n"
        "Aide : /helpssh"
    )


async def listssh(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    async with context.application.bot_data["session_factory"]() as session:
        rows = list(
            (await session.execute(
                select(DevSshAccount).where(DevSshAccount.telegram_id == update.effective_user.id).order_by(DevSshAccount.id.desc())
            )).scalars().all()
        )
    if not rows:
        await update.effective_message.reply_text("Aucun SSH.\n/addssh pour en ajouter.")
        return
    lines = []
    for r in rows[:40]:
        exp = r.expires_at.strftime("%d/%m/%Y") if r.expires_at else "-"
        lines.append(f"#{r.id} | {r.host}:{r.ssh_port}@{r.username} | exp={exp}")
    await update.effective_message.reply_text("\n".join(lines))


async def delssh(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Utilisation : /delssh <id>\nAide : /helpssh")
        return
    sid = int(context.args[0])
    async with context.application.bot_data["session_factory"]() as session:
        row = await session.get(DevSshAccount, sid)
        if row is None or row.telegram_id != update.effective_user.id:
            await update.effective_message.reply_text("SSH introuvable.")
            return
        await session.delete(row)
        await session.commit()
    await update.effective_message.reply_text(f"SSH #{sid} supprimé.")


# ---- config messages ----
async def setcongmess(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    context.user_data.clear()
    context.user_data["wizard"] = "setcongmess"
    context.user_data["wiz_step"] = "message"
    await update.effective_message.reply_text(
        "Envoyez le texte du configmessage (HTML possible).\n"
        "Il sera tiré au hasard parmi vos messages.\nAide : /helpcongmess"
    )


async def showcongmess(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    async with context.application.bot_data["session_factory"]() as session:
        rows = list(
            (await session.execute(
                select(DevConfigMessage).where(DevConfigMessage.telegram_id == update.effective_user.id).order_by(DevConfigMessage.id.desc())
            )).scalars().all()
        )
    if not rows:
        await update.effective_message.reply_text("Aucun message.\n/setcongmess pour en ajouter.")
        return
    lines = [f"#{r.id} | {r.message[:80]}" for r in rows[:40]]
    await update.effective_message.reply_text("\n".join(lines))


async def delcongmess(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_dev(update, context):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Utilisation : /delcongmess <id>\nAide : /helpcongmess")
        return
    mid = int(context.args[0])
    async with context.application.bot_data["session_factory"]() as session:
        row = await session.get(DevConfigMessage, mid)
        if row is None or row.telegram_id != update.effective_user.id:
            await update.effective_message.reply_text("Message introuvable.")
            return
        await session.delete(row)
        await session.commit()
    await update.effective_message.reply_text(f"Message #{mid} supprimé.")


async def handle_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Traite un message si un wizard est actif. Retourne True si consommé."""
    state = context.user_data
    wizard = state.get("wizard")
    if not wizard:
        return False
    text = (update.effective_message.text or "").strip()
    user = update.effective_user
    params: ParamsService = context.application.bot_data["params"]
    step = state.get("wiz_step")

    if wizard == "addpayload":
        if step == "country":
            if text not in params.countries():
                await update.effective_message.reply_text("Pays invalide.")
                return True
            state["wiz_country"] = text
            state["wiz_step"] = "network"
            nets = params.networks(text)
            await update.effective_message.reply_text(
                "Choisissez le réseau :",
                reply_markup=ReplyKeyboardMarkup(choices_keyboard(nets), resize_keyboard=True, one_time_keyboard=True),
            )
            return True
        if step == "network":
            country = state["wiz_country"]
            if text not in params.networks(country):
                await update.effective_message.reply_text("Réseau invalide.")
                return True
            state["wiz_network"] = text
            state["wiz_step"] = "payload"
            await update.effective_message.reply_text("Envoyez le texte du payload :")
            return True
        if step == "payload":
            state["wiz_payload"] = text
            state["wiz_step"] = "qty"
            await update.effective_message.reply_text(
                "Quantité en Mo (nombre entier).\nPour illimité, envoyez 0 :"
            )
            return True
        if step == "qty":
            try:
                qty = int(text)
                if qty < 0:
                    raise ValueError
            except ValueError:
                await update.effective_message.reply_text("Nombre invalide. 0 = illimité.")
                return True
            async with context.application.bot_data["session_factory"]() as session:
                row = DevPayload(
                    telegram_id=user.id,
                    pays=state["wiz_country"],
                    reseau=state["wiz_network"],
                    quantite_mo=qty,
                    payload=state["wiz_payload"],
                    description="",
                )
                session.add(row)
                await session.commit()
                await session.refresh(row)
            context.user_data.clear()
            await update.effective_message.reply_text(
                f"Payload #{row.id} ajouté ({row.pays}/{row.reseau}, {qty} Mo)."
            )
            return True

    if wizard == "addsni":
        if step == "country":
            if text not in params.countries():
                await update.effective_message.reply_text("Pays invalide.")
                return True
            state["wiz_country"] = text
            state["wiz_step"] = "network"
            nets = params.networks(text)
            await update.effective_message.reply_text(
                "Choisissez le réseau :",
                reply_markup=ReplyKeyboardMarkup(choices_keyboard(nets), resize_keyboard=True, one_time_keyboard=True),
            )
            return True
        if step == "network":
            country = state["wiz_country"]
            if text not in params.networks(country):
                await update.effective_message.reply_text("Réseau invalide.")
                return True
            state["wiz_network"] = text
            state["wiz_step"] = "sni"
            await update.effective_message.reply_text("Envoyez le SNI (ex: facebook.com) :")
            return True
        if step == "sni":
            async with context.application.bot_data["session_factory"]() as session:
                row = DevSni(
                    telegram_id=user.id,
                    pays=state["wiz_country"],
                    reseau=state["wiz_network"],
                    sni=text,
                    description="",
                )
                session.add(row)
                await session.commit()
                await session.refresh(row)
            context.user_data.clear()
            await update.effective_message.reply_text(f"SNI #{row.id} ajouté ({row.pays}/{row.reseau}).")
            return True

    if wizard == "addssh":
        if step == "line":
            try:
                host, port, username, password = parse_ssh_line(text)
            except ValueError as exc:
                await update.effective_message.reply_text(f"{exc}\nAide : /helpssh")
                return True
            state["wiz_ssh"] = {"host": host, "port": port, "user": username, "pass": password}
            state["wiz_step"] = "expiry"
            await update.effective_message.reply_text(
                "Date d'expiration du compte SSH (JJ/MM/AAAA) :\nOu envoyez 0 pour sans expiration."
            )
            return True
        if step == "expiry":
            data = state["wiz_ssh"]
            expires = None
            if text.strip() != "0":
                try:
                    expires = parse_date_dmy(text).replace(hour=23, minute=59, second=59)
                except ValueError as exc:
                    await update.effective_message.reply_text(str(exc))
                    return True
            async with context.application.bot_data["session_factory"]() as session:
                row = DevSshAccount(
                    telegram_id=user.id,
                    host=data["host"],
                    ssh_port=data["port"],
                    ssh_ssl_port="443",
                    username=data["user"],
                    password=data["pass"],
                    expires_at=expires,
                )
                session.add(row)
                await session.commit()
                await session.refresh(row)
            context.user_data.clear()
            await update.effective_message.reply_text(f"SSH #{row.id} ajouté ({row.host}:{row.ssh_port}).")
            return True

    if wizard == "setcongmess" and step == "message":
        async with context.application.bot_data["session_factory"]() as session:
            row = DevConfigMessage(telegram_id=user.id, message=text, description="")
            session.add(row)
            await session.commit()
            await session.refresh(row)
        context.user_data.clear()
        await update.effective_message.reply_text(f"Configmessage #{row.id} enregistré.")
        return True

    return False
