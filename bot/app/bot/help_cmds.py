from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide générale\n\n"
        "/start — générer un fichier VPN\n"
        "/cancel — annuler le parcours\n"
        "/status — quota et type de compte\n"
        "/premium — offre Premium\n\n"
        "Comptes spéciaux :\n"
        "/helppremium — compte premium\n"
        "/helpdev — compte développeur\n"
        "/helpschedule — publications auto (admin)\n"
        "/guide — guide complet de gestion du bot\n"
        "/helpux — quotas et textes (admin)\n\n"
        "Dev : /helppayload /helpsni /helpssh /helpcongmess"
    )


async def helppremium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide Premium (admin)\n\n"
        "/addpremium <user_id> JJ/MM/AAAA\n"
        "  Active le premium jusqu'à la date indiquée.\n"
        "  Avantages : 10 générations/jour, configs 4 jours,\n"
        "  payloads prioritaires ≥ 200 Mo (0 = illimité).\n\n"
        "/delpremium <user_id>\n"
        "/alertpremium <jours>\n"
        "  Avertit l'utilisateur N jours avant expiration.\n\n"
        "Exemple : /addpremium 123456789 31/12/2026"
    )


async def helpdev(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide Développeur\n\n"
        "Admin :\n"
        "/adddev <user_id>\n"
        "/deldev <user_id>\n"
        "/linkdev <user_id> <chat_id>\n"
        "/unlinkdev <user_id> <chat_id>\n\n"
        "Développeur :\n"
        "/dev — menu\n"
        "/addpayload /listpayload /delpayload <id>\n"
        "/addsni /listsni /delsni <id>\n"
        "/addssh /listssh /delssh <id>\n"
        "/setcongmess /showcongmess /delcongmess <id>\n\n"
        "Vos params sont prioritaires en génération privée\n"
        "et pour les publications /schedule liées à votre compte.\n"
        "Sinon, les params globaux du bot sont utilisés."
    )


async def helppayload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide payloads (dev)\n\n"
        "/addpayload — assistant pays → réseau → payload → Mo\n"
        "  quantite_mo : 0 = illimité\n"
        "/listpayload — liste vos payloads\n"
        "/delpayload <id> — supprimer\n"
        "Les payloads sont liés à un pays et un réseau."
    )


async def helpsni(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide SNI (dev)\n\n"
        "/addsni — assistant pays → réseau → sni\n"
        "/listsni\n"
        "/delsni <id>"
    )


async def helpssh(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide SSH (dev)\n\n"
        "/addssh — format : ip:port@username:password\n"
        "  puis date d'expiration JJ/MM/AAAA (ou 0)\n"
        "/listssh\n"
        "/delssh <id>\n"
        "Exemple : 140.99.1.2:22@user:pass123"
    )


async def helpcongmess(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide configmessage (dev)\n\n"
        "/setcongmess — ajouter un message\n"
        "/showcongmess — lister\n"
        "/delcongmess <id>\n"
        "Les messages sont stockés à part et tirés au hasard\n"
        "(pas liés pays/réseau)."
    )


async def helpschedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide schedule (admin)\n\n"
        "/schedule <chat_id> <dev_id> <debut> <fin> <freq_h> <vpn>\n"
        "  debut/fin = JJ/MM/AAAA HH:MM\n"
        "  vpn = ehi | netmod | darktunnel | hat | random\n"
        "  pays/réseau tirés au hasard à chaque publication\n"
        "  nom de fichier contient l'abréviation du pays\n\n"
        "Exemple :\n"
        "/schedule -100123456 555 01/10/2026 12:00 15/10/2026 18:00 6 random\n\n"
        "/listschedules\n"
        "/unschedule <id>"
    )


async def helpux(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Aide UX / économie (admin)\n\n"
        "Quotas :\n"
        "/setquota free <n>\n"
        "/setquota premium <n>\n\n"
        "Durée des configs (jours) :\n"
        "/setdays free <n>\n"
        "/setdays premium <n>\n\n"
        "Textes (HTML possible) :\n"
        "/setpremium <texte> — contenu de /premium\n"
        "/setpremiuminvite <texte> — après une gén gratuite\n"
        "/setpremiumblock <texte> — quota épuisé\n"
        "/setpremiumremind <texte> — rappel avant expiration\n\n"
        "Variables utilisables dans les textes :\n"
        "{quota_free} {quota_premium} {days_free} {days_premium} {contacts}\n\n"
        "Sans argument, la commande affiche la valeur actuelle.\n"
        "Avantage Premium SSH : serveurs Europe (vpneurope)."
    )
