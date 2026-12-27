"""Assemblage de l'Application python-telegram-bot v20 (Vercel / Koyeb / local)."""
from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    TypeHandler,
    filters,
)

from app.bot.activity_middleware import activity_log_handler
from app.bot.admin import (
    addchannel,
    adddev,
    addpremium,
    addpremiumplus,
    alertpremium,
    debug,
    delchannel,
    deldev,
    delpremium,
    delpremiumplus,
    filemess,
    guide,
    linkdev,
    listchannels,
    listschedules,
    mess,
    panel,
    schedule,
    schedules,
    set_contacts,
    set_description,
    set_links,
    setchannelmsg,
    setchannelnudge,
    setdays,
    setorangebroadcastmsg,
    setorangequota,
    setorangequotamsg,
    setorangeservermsg,
    setorangeserverprefix,
    setplushours,
    setpremium,
    setpremiumblock,
    setpremiuminvite,
    setpremiumnudge,
    setpremiumnudgecount,
    setpremiumremind,
    setquota,
    setreferral,
    settings_view,
    setwatermark,
    showorangebroadcastmsg,
    showorangequota,
    showorangeservermsg,
    ssh,
    stats,
    testorangebroadcast,
    unlinkdev,
    unschedule,
    users,
)
from app.bot.admin_logs import logs_cmd, logs_recent_cmd
from app.bot.admin_pub_dev import setdevguide, setpubintro
from app.bot.dev import (
    addpayload,
    addsni,
    addssh,
    delcongmess,
    delpayload,
    delsni,
    delssh,
    listpayload,
    listsni,
    listssh,
    setcongmess,
    showcongmess,
)
from app.bot.handlers import cancel, cgu_cmd, gen_cmd, generate, start
from app.bot.help_cmds import (
    help_cmd,
    helpcongmess,
    helpdev,
    helppayload,
    helppremium,
    helpschedule,
    helpsni,
    helpssh,
    helpux,
)
from app.bot.orange import (
    addlist,
    addorange,
    dellist,
    delorange,
    listorange,
    listscrape,
    on_orange_callback,
)
from app.bot.ux import premium_cmd, status_cmd
from app.bot.orange2_admin import register_orange2_admin
from app.bot.orange2_flow import register_orange2_flow
from app.bot.orange2_accounts_admin import register_orange2_accounts_admin
from app.bot.broadcast_admin import register_broadcast_admin
import app.db.orange2_models  # noqa: F401

log = logging.getLogger(__name__)


def build_application(token: str, services: dict) -> Application:
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN est obligatoire")
    application = Application.builder().token(token).build()
    application.bot_data.update(services)

    application.add_handler(TypeHandler(Update, activity_log_handler), group=-1)

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("gen", gen_cmd))
    application.add_handler(CommandHandler("cgu", cgu_cmd))
    application.add_handler(CommandHandler("cancel", cancel))
    application.add_handler(CommandHandler("help", help_cmd))
    application.add_handler(CommandHandler("premium", premium_cmd))
    application.add_handler(CommandHandler("status", status_cmd))

    application.add_handler(CommandHandler("logs", logs_cmd))
    application.add_handler(CommandHandler("logs_recent", logs_recent_cmd))
    application.add_handler(CommandHandler("setpubintro", setpubintro))
    application.add_handler(CommandHandler("setdevguide", setdevguide))

    application.add_handler(CommandHandler("debug", debug))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("users", users))
    application.add_handler(CommandHandler("ssh", ssh))
    application.add_handler(CommandHandler("panel", panel))
    application.add_handler(CommandHandler("settings", settings_view))
    application.add_handler(CommandHandler("setdescription", set_description))
    application.add_handler(CommandHandler("setcontacts", set_contacts))
    application.add_handler(CommandHandler("setlinks", set_links))

    application.add_handler(CommandHandler("addpremium", addpremium))
    application.add_handler(CommandHandler("delpremium", delpremium))
    application.add_handler(CommandHandler("alertpremium", alertpremium))
    application.add_handler(CommandHandler("addpremiumplus", addpremiumplus))
    application.add_handler(CommandHandler("delpremiumplus", delpremiumplus))
    application.add_handler(CommandHandler("adddev", adddev))
    application.add_handler(CommandHandler("deldev", deldev))
    application.add_handler(CommandHandler("linkdev", linkdev))
    application.add_handler(CommandHandler("unlinkdev", unlinkdev))

    application.add_handler(CommandHandler("schedule", schedule))
    application.add_handler(CommandHandler("listschedules", listschedules))
    application.add_handler(CommandHandler("schedules", schedules))
    application.add_handler(CommandHandler("unschedule", unschedule))
    application.add_handler(CommandHandler("setquota", setquota))
    application.add_handler(CommandHandler("setdays", setdays))
    application.add_handler(CommandHandler("setplushours", setplushours))
    application.add_handler(CommandHandler("setwatermark", setwatermark))
    application.add_handler(CommandHandler("setpremium", setpremium))
    application.add_handler(CommandHandler("setpremiuminvite", setpremiuminvite))
    application.add_handler(CommandHandler("setpremiumblock", setpremiumblock))
    application.add_handler(CommandHandler("setpremiumremind", setpremiumremind))
    application.add_handler(CommandHandler("setpremiumnudge", setpremiumnudge))
    application.add_handler(CommandHandler("setpremiumnudgecount", setpremiumnudgecount))
    application.add_handler(CommandHandler("setreferral", setreferral))
    application.add_handler(CommandHandler("mess", mess))
    application.add_handler(CommandHandler("filemess", filemess))
    application.add_handler(CommandHandler("guide", guide))

    application.add_handler(CommandHandler("addchannel", addchannel))
    application.add_handler(CommandHandler("delchannel", delchannel))
    application.add_handler(CommandHandler("listchannels", listchannels))
    application.add_handler(CommandHandler("setchannelmsg", setchannelmsg))
    application.add_handler(CommandHandler("setchannelnudge", setchannelnudge))

    application.add_handler(CommandHandler("addpayload", addpayload))
    application.add_handler(CommandHandler("listpayload", listpayload))
    application.add_handler(CommandHandler("delpayload", delpayload))
    application.add_handler(CommandHandler("addsni", addsni))
    application.add_handler(CommandHandler("listsni", listsni))
    application.add_handler(CommandHandler("delsni", delsni))
    application.add_handler(CommandHandler("addssh", addssh))
    application.add_handler(CommandHandler("listssh", listssh))
    application.add_handler(CommandHandler("delssh", delssh))
    application.add_handler(CommandHandler("setcongmess", setcongmess))
    application.add_handler(CommandHandler("showcongmess", showcongmess))
    application.add_handler(CommandHandler("delcongmess", delcongmess))

    application.add_handler(CommandHandler("helppremium", helppremium))
    application.add_handler(CommandHandler("helpdev", helpdev))
    application.add_handler(CommandHandler("helppayload", helppayload))
    application.add_handler(CommandHandler("helpsni", helpsni))
    application.add_handler(CommandHandler("helpssh", helpssh))
    application.add_handler(CommandHandler("helpcongmess", helpcongmess))
    application.add_handler(CommandHandler("helpschedule", helpschedule))
    application.add_handler(CommandHandler("helpux", helpux))

    application.add_handler(CommandHandler("setorangeservermsg", setorangeservermsg))
    application.add_handler(CommandHandler("showorangeservermsg", showorangeservermsg))
    application.add_handler(CommandHandler("setorangebroadcastmsg", setorangebroadcastmsg))
    application.add_handler(CommandHandler("showorangebroadcastmsg", showorangebroadcastmsg))
    application.add_handler(CommandHandler("setorangeserverprefix", setorangeserverprefix))
    application.add_handler(CommandHandler("testorangebroadcast", testorangebroadcast))
    application.add_handler(CommandHandler("setorangequota", setorangequota))
    application.add_handler(CommandHandler("showorangequota", showorangequota))
    application.add_handler(CommandHandler("setorangequotamsg", setorangequotamsg))
    application.add_handler(CommandHandler("addlist", addlist))
    application.add_handler(CommandHandler("dellist", dellist))
    application.add_handler(CommandHandler("listscrape", listscrape))
    application.add_handler(CommandHandler("addorange", addorange))
    application.add_handler(CommandHandler("listorange", listorange))
    application.add_handler(CommandHandler("delorange", delorange))

    register_orange2_admin(application)
    register_orange2_flow(application)
    register_orange2_accounts_admin(application)
    register_broadcast_admin(application)

    application.add_handler(
        CallbackQueryHandler(on_orange_callback, pattern=r"^(?:orange_illimite|orange_srv:\d+)$")
    )
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, generate))
    return application
