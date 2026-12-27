"""Register before generic handlers; recognizes underscores and typed hyphens."""
import re
from telegram.ext import MessageHandler, filters
from app.services.orange2_policy import SETTINGS
from app.services.orange2_settings import load, save
PATTERN = r'^/(?:set[-_]orange2[-_][a-z_-]+|orange2[-_]settings)(?:@[A-Za-z0-9_]+)?(?:\s|$)'

def authorized(user_id, admin_ids):
    return user_id is not None and user_id in admin_ids

def parse(text):
    command, *rest = text.strip().split(maxsplit=1)
    command = command.split('@', 1)[0].lstrip('/').replace('-', '_')
    if command == 'orange2_settings':
        return None, ''
    return command.removeprefix('set_orange2_'), rest[0] if rest else ''

async def command(update, context):
    message = update.effective_message
    if message is None:
        return
    services = context.application.bot_data
    user = update.effective_user
    if not authorized(user.id if user else None, services['settings'].admin_id_set):
        await message.reply_text('Commande réservée aux administrateurs.')
        return
    text = message.text or ''
    token = text.split(maxsplit=1)[0]
    if '@' in token and token.split('@', 1)[1].lower() != context.bot.username.lower():
        return
    key, value = parse(text)
    try:
        async with services['session_factory']() as session:
            if key is None:
                values = await load(session)
                lines = ['Réglages Orange 2 :']
                lines.extend(f'{k} = {v}' for k, v in values.items())
                lines.append('\nModifier : /set_orange2_free_quota 2\nLes formes avec tirets sont aussi acceptées.')
                output = '\n'.join(lines)
                for offset in range(0, len(output), 3500):
                    await message.reply_text(output[offset:offset+3500])
                return
            if key not in SETTINGS:
                await message.reply_text('Réglage inconnu. Voir /orange2_settings.')
                return
            if not value:
                await message.reply_text(f'Usage : /set_orange2_{key} VALEUR')
                return
            normalized = await save(session, key, value)
            await session.commit()
        await message.reply_text(f'Orange 2 — {key} : {normalized}')
    except ValueError as exc:
        await message.reply_text(str(exc))

def register_orange2_admin(application):
    application.add_handler(MessageHandler(filters.TEXT & filters.Regex(re.compile(PATTERN)), command))
