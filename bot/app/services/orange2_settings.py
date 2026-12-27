"""Reuse BotSetting without changing existing Orange defaults."""
from app.services.bot_settings import get_setting, set_setting
from app.services.orange2_policy import SETTINGS, check_consistency, defaults, validate

async def load(session):
    values = defaults()
    for key in SETTINGS:
        raw = await get_setting(session, 'orange2_' + key)
        if raw:
            values[key] = validate(key, raw)
    check_consistency(values)
    return values

async def save(session, key, value):
    from sqlalchemy import text
    if session.get_bind().dialect.name == 'postgresql':
        await session.execute(text('SELECT pg_advisory_xact_lock(7802402)'))
    values = await load(session)
    values[key] = validate(key, value)
    check_consistency(values)
    await set_setting(session, 'orange2_' + key, values[key])
    return values[key]
