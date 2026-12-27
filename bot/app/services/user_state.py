from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select

from app.db.models import User


async def load_user_state(session_factory, telegram_id: int) -> dict[str, Any]:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
        if not user or not user.conversation_state:
            return {}
        try:
            value = json.loads(user.conversation_state)
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            return {}


async def save_user_state(session_factory, telegram_id: int, state: dict[str, Any]) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
        if user is None:
            user = User(telegram_id=telegram_id, daily_quota=1)
            session.add(user)
            await session.flush()
        user.conversation_state = json.dumps(state, ensure_ascii=False)
        await session.commit()
