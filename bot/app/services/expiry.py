from __future__ import annotations

from datetime import datetime, timedelta, timezone


def expiry_from_days(days: int, now: datetime | None = None) -> int:
    if days < 0:
        raise ValueError("La durée ne peut pas être négative")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return int((current + timedelta(days=days)).timestamp()) if days else 0


def utc_datetime(timestamp: int) -> datetime | None:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc) if timestamp else None
