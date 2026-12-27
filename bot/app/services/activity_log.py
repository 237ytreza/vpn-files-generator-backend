"""Journal d'activité utilisateur — indexé par telegram_id, ordre chrono."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UserActivityLog

log = logging.getLogger(__name__)

RETENTION_DAYS = 90


async def log_activity(
    session: AsyncSession,
    *,
    telegram_id: int,
    action: str,
    username: str | None = None,
    full_name: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    try:
        row = UserActivityLog(
            telegram_id=int(telegram_id),
            username=(username or "")[:128] or None,
            full_name=(full_name or "")[:256] or None,
            action=(action or "unknown")[:128],
            details=details or {},
            created_at=datetime.utcnow(),
        )
        session.add(row)
        await session.commit()
    except Exception:
        log.exception("log_activity failed action=%s uid=%s", action, telegram_id)
        try:
            await session.rollback()
        except Exception:
            pass


async def log_from_update(session_factory, update, action: str, details: dict | None = None) -> None:
    user = update.effective_user if update else None
    if not user:
        return
    name = " ".join(x for x in [user.first_name, user.last_name] if x)
    async with session_factory() as session:
        await log_activity(
            session,
            telegram_id=user.id,
            username=user.username,
            full_name=name,
            action=action,
            details=details or {},
        )


async def fetch_user_logs(
    session: AsyncSession, telegram_id: int, limit: int = 50
) -> list[UserActivityLog]:
    res = await session.execute(
        select(UserActivityLog)
        .where(UserActivityLog.telegram_id == telegram_id)
        .order_by(UserActivityLog.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())


async def fetch_recent_logs(session: AsyncSession, limit: int = 40) -> list[UserActivityLog]:
    res = await session.execute(
        select(UserActivityLog)
        .order_by(UserActivityLog.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())


async def purge_old_logs(session: AsyncSession, days: int = RETENTION_DAYS) -> int:
    cutoff = datetime.utcnow() - timedelta(days=days)
    res = await session.execute(
        delete(UserActivityLog).where(UserActivityLog.created_at < cutoff)
    )
    await session.commit()
    return res.rowcount or 0


def format_log_line(row: UserActivityLog) -> str:
    ts = row.created_at.strftime("%Y-%m-%d %H:%M:%S") if row.created_at else "?"
    det = ""
    if row.details:
        try:
            det = " " + json.dumps(row.details, ensure_ascii=False)[:200]
        except Exception:
            det = " " + str(row.details)[:200]
    return f"{ts} | {row.action}{det}"
