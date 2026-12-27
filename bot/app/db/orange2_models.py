"""Tables Orange 2 (indépendantes de orange_files / orange_quota_events).

Importer ce module avant init_db() pour que Base.metadata.create_all les voie ;
en production, exécuter plutôt sql/002_orange2_tables.sql.
Dates : UTC naïf, comme le reste du dépôt.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models import Base


class Orange2Account(Base):
    __tablename__ = 'orange2_accounts'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    domain: Mapped[str] = mapped_column(String(255))                 # domaine réellement retourné par le fournisseur
    ssh_host: Mapped[str] = mapped_column(String(64), default='18.64.211.67')
    ssh_port: Mapped[str] = mapped_column(String(8), default='80')
    username: Mapped[str] = mapped_column(String(128))
    password_encrypted: Mapped[str] = mapped_column(Text)            # Fernet (SSH_DB_KEY), jamais en clair
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)  # expiration réelle fournie, jamais inventée
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default='manual')
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Orange2Delivery(Base):
    __tablename__ = 'orange2_deliveries'
    __table_args__ = (
        UniqueConstraint('request_key', name='uq_orange2_deliveries_request_key'),
        Index('ix_orange2_deliveries_user_window', 'telegram_id', 'reserved_at'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger)
    account_id: Mapped[int] = mapped_column(Integer, index=True)
    vpn_type: Mapped[str] = mapped_column(String(16))                # netmod | darktunnel
    plan: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), index=True)      # reserved|confirmed|released|uncertain
    request_key: Mapped[str] = mapped_column(String(128))            # id du callback Telegram : idempotence
    reserved_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    file_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
