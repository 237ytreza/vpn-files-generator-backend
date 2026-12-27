from __future__ import annotations

from urllib.parse import quote

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from app.services.bot_settings import get_setting
from app.services.referrals import get_or_create_code, stats_for
from .reply import send_text


def _bot_username(context: ContextTypes.DEFAULT_TYPE) -> str:
    settings = context.application.bot_data.get("settings")
    username = (getattr(settings, "bot_username", None) or "").strip().lstrip("@")
    if username:
        return username
    bot = context.bot
    # fallback filled at runtime if getMe was cached
    return getattr(bot, "username", None) or "vpn_files_generator_bot"


async def parrainage(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user:
        return
    session_factory = context.application.bot_data["session_factory"]
    username = _bot_username(context)
    async with session_factory() as session:
        code_row = await get_or_create_code(session, user.id)
        await session.commit()
        code = code_row.code
        st = await stats_for(session, user.id)
        share_tpl = await get_setting(session, "ref_share_text") or "Génère tes configs VPN : {link}"

    link = f"https://t.me/{username}?start=ref_{code}"
    try:
        share_msg = share_tpl.format(link=link)
    except Exception:
        share_msg = f"{share_tpl}\n{link}"

    text = (
        f"🎁 <b>Parrainage</b>\n\n"
        f"Ton lien unique :\n<code>{link}</code>\n\n"
        f"📊 Filleuls : <b>{st['total']}</b> "
        f"(dont {st['premium']} passés Premium)\n"
        f"📅 Jours gagnés ce mois : <b>{st['month_days']}/{st['month_cap']}</b>\n\n"
        f"Règles actuelles :\n"
        f"• Tous les <b>{st['batch_size']}</b> filleuls → <b>{st['batch_days']}</b> j Premium\n"
        f"• Tous les <b>{st['premium_batch_size']}</b> filleuls Premium → "
        f"<b>{st['premium_batch_days']}</b> j\n"
        f"• Nouveau filleul → <b>{st['referee_days']}</b> j offerts\n\n"
        f"Partage ton lien : la récompense dépend uniquement des filleuls réels."
    )

    q = quote(share_msg)
    url_q = quote(link, safe="")
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "Telegram",
                    url=f"https://t.me/share/url?url={url_q}&text={quote(share_msg.replace(link, '').strip() or 'Configs VPN')}",
                ),
                InlineKeyboardButton(
                    "WhatsApp",
                    url=f"https://wa.me/?text={q}",
                ),
            ],
            [
                InlineKeyboardButton(
                    "X (Twitter)",
                    url=f"https://twitter.com/intent/tweet?text={q}",
                ),
                InlineKeyboardButton(
                    "Facebook",
                    url=f"https://www.facebook.com/sharer/sharer.php?u={url_q}",
                ),
            ],
        ]
    )
    await send_text(
        update.effective_message,
        text,
        session_factory=session_factory,
        reply_markup=keyboard,
    )
