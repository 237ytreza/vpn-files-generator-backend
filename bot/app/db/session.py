from __future__ import annotations

from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.models import Base


def _async_database_url(url: str) -> str:
    url = url.replace("?sslmode=require", "?ssl=require").replace("&sslmode=require", "&ssl=require")
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url.removeprefix("postgresql://")
    if url.startswith("postgresql+asyncpg://") and "prepared_statement_cache_size=" not in url:
        separator = "&" if "?" in url else "?"
        url += f"{separator}prepared_statement_cache_size=0"
    return url


_database_url = _async_database_url(settings.database_url)
_engine_options: dict = {"future": True}

# Vercel réutilise parfois une même instance serverless, tandis que Supabase
# Transaction Pooler gère déjà le multiplexage. NullPool évite de réutiliser
# un socket asyncpg devenu invalide entre deux invocations. Les statements
# préparés doivent aussi être désactivés avec PgBouncer/Transaction Pooler.
if _database_url.startswith("postgresql+asyncpg://"):
    _engine_options.update({
        "poolclass": NullPool,
        "connect_args": {"statement_cache_size": 0},
    })

engine = create_async_engine(_database_url, **_engine_options)
session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _ensure_extra_columns(connection) -> None:
    from sqlalchemy import inspect, text
    inspector = inspect(connection)
    if "scheduled_jobs" not in inspector.get_table_names():
        return
    existing = {c["name"] for c in inspector.get_columns("scheduled_jobs")}
    dialect = connection.dialect.name
    if "dev_telegram_id" not in existing:
        connection.execute(text("ALTER TABLE scheduled_jobs ADD COLUMN dev_telegram_id BIGINT"))
    if "end_at" not in existing:
        coltype = "TIMESTAMP" if dialect == "postgresql" else "DATETIME"
        connection.execute(text(f"ALTER TABLE scheduled_jobs ADD COLUMN end_at {coltype}"))


async def init_db() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await connection.run_sync(_ensure_extra_columns)


async def close_db() -> None:
    await engine.dispose()
