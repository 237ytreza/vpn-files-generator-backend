from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Generation, GenerationStatus
from .generator import GeneratedArtifact


def naive_utc(value: datetime | None) -> datetime | None:
    """Convertit en datetime naïf UTC : les colonnes sont TIMESTAMP WITHOUT
    TIME ZONE et asyncpg refuse de mélanger aware/naive."""
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


async def record_success(session: AsyncSession, telegram_id: int, artifact: GeneratedArtifact, expires_at: datetime | None = None) -> Generation:
    entry = Generation(telegram_id=telegram_id, vpn_type=artifact.vpn_type, filename=artifact.path.name, status=GenerationStatus.SUCCESS, sha256=artifact.sha256, file_size=artifact.size, expires_at=naive_utc(expires_at))
    session.add(entry)
    await session.flush()
    return entry


async def record_failure(session: AsyncSession, telegram_id: int, vpn_type: str, error_message: str) -> Generation:
    entry = Generation(telegram_id=telegram_id, vpn_type=vpn_type, status=GenerationStatus.FAILED, error_message=error_message[:4000])
    session.add(entry)
    await session.flush()
    return entry
