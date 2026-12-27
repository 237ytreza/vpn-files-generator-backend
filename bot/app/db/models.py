from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Index, Integer, String, Text, UniqueConstraint, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class GenerationStatus(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="fr")
    daily_quota: Mapped[int] = mapped_column(Integer, default=1)
    is_banned: Mapped[bool] = mapped_column(default=False)
    conversation_state: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Generation(Base):
    __tablename__ = "generations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    vpn_type: Mapped[str] = mapped_column(String(32))
    filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class QuotaUsage(Base):
    __tablename__ = "quota_usage"
    __table_args__ = (UniqueConstraint("telegram_id", "usage_date", name="uq_quota_user_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    usage_date: Mapped[date] = mapped_column(Date, index=True)
    count: Mapped[int] = mapped_column(Integer, default=0)


class SSHAccount(Base):
    __tablename__ = "ssh_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(64), index=True)
    country: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    region: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True, index=True)
    cycle_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    host: Mapped[str] = mapped_column(String(255))
    ssh_port: Mapped[str] = mapped_column(String(16), default="22")
    ssh_ssl_port: Mapped[str] = mapped_column(String(16), default="443")
    username: Mapped[str] = mapped_column(String(255))
    password_encrypted: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0, index=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SSHProvisionAttempt(Base):
    __tablename__ = "ssh_provision_attempts"
    __table_args__ = (UniqueConstraint("cycle_id", "source_url", "slot", name="uq_ssh_cycle_url_slot"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cycle_id: Mapped[str] = mapped_column(String(64), index=True)
    source_url: Mapped[str] = mapped_column(Text, index=True)
    country: Mapped[str] = mapped_column(String(128))
    region: Mapped[str] = mapped_column(String(32))
    slot: Mapped[int] = mapped_column(Integer)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="failed")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_attempt_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class BotSetting(Base):
    __tablename__ = "bot_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ProcessedTelegramUpdate(Base):
    """Idempotence webhook : évite de retraiter le même update_id (retries Telegram)."""
    __tablename__ = "processed_telegram_updates"

    update_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    processed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class BroadcastSendLog(Base):
    """Destinataires déjà servis pour une diffusion (anti double-envoi si retry)."""
    __tablename__ = "broadcast_send_logs"
    __table_args__ = (UniqueConstraint("run_key", "telegram_id", name="uq_broadcast_run_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_key: Mapped[str] = mapped_column(String(64), index=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ScheduledJob(Base):
    __tablename__ = "scheduled_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_by: Mapped[int] = mapped_column(BigInteger, index=True)
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    interval_seconds: Mapped[int] = mapped_column(Integer)
    vpn_types: Mapped[str] = mapped_column(Text, default="netmod")
    target_chat_ids: Mapped[str] = mapped_column(Text, default="")
    files_per_run: Mapped[int] = mapped_column(Integer, default=1)
    caption: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(default=True, index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    next_run_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    dev_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class PremiumAccount(Base):
    __tablename__ = "premium_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    alert_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DevAccount(Base):
    __tablename__ = "dev_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    created_by: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DevChatLink(Base):
    __tablename__ = "dev_chat_links"
    __table_args__ = (UniqueConstraint("telegram_id", "chat_id", name="uq_dev_chat"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DevPayload(Base):
    __tablename__ = "dev_payloads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    pays: Mapped[str] = mapped_column(String(128), index=True)
    reseau: Mapped[str] = mapped_column(String(128), index=True)
    quantite_mo: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DevSni(Base):
    __tablename__ = "dev_snis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    pays: Mapped[str] = mapped_column(String(128), index=True)
    reseau: Mapped[str] = mapped_column(String(128), index=True)
    sni: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DevConfigMessage(Base):
    __tablename__ = "dev_config_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    message: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DevSshAccount(Base):
    __tablename__ = "dev_ssh_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    host: Mapped[str] = mapped_column(String(255))
    ssh_port: Mapped[str] = mapped_column(String(16), default="22")
    ssh_ssl_port: Mapped[str] = mapped_column(String(16), default="443")
    username: Mapped[str] = mapped_column(String(255))
    password: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class RequiredChannel(Base):
    """Canaux/chaînes obligatoires avant génération."""
    __tablename__ = "required_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    invite_link: Mapped[str] = mapped_column(String(512), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ChannelNudgeLog(Base):
    """Invitations canaux obligatoires — compteur par user et jour UTC."""
    __tablename__ = "channel_nudge_logs"
    __table_args__ = (UniqueConstraint("telegram_id", "day_id", name="uq_channel_nudge_user_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    day_id: Mapped[str] = mapped_column(String(16), index=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PremiumNudgeLog(Base):
    """Compteur d'invitations Premium par user et par semaine ISO."""
    __tablename__ = "premium_nudge_logs"
    __table_args__ = (UniqueConstraint("telegram_id", "week_id", name="uq_nudge_user_week"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    week_id: Mapped[str] = mapped_column(String(16), index=True)  # ex. 2026-W40
    count: Mapped[int] = mapped_column(Integer, default=0)
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ReferralCode(Base):
    """Code de parrainage unique par utilisateur."""
    __tablename__ = "referral_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Referral(Base):
    """Relation parrain → filleul (1 filleul = 1 seul parrain)."""
    __tablename__ = "referrals"
    __table_args__ = (UniqueConstraint("referee_id", name="uq_referral_referee"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referrer_id: Mapped[int] = mapped_column(BigInteger, index=True)
    referee_id: Mapped[int] = mapped_column(BigInteger, index=True)
    code: Mapped[str] = mapped_column(String(32), default="")
    # started = inscrit via lien ; premium_converted = filleul passé premium (admin)
    status: Mapped[str] = mapped_column(String(32), default="started")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    premium_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ReferralRewardLog(Base):
    """Jours Premium crédités via parrainage (pour plafond mensuel)."""
    __tablename__ = "referral_reward_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    days: Mapped[int] = mapped_column(Integer, default=0)
    reason: Mapped[str] = mapped_column(String(64), default="")
    year_month: Mapped[str] = mapped_column(String(7), index=True)  # YYYY-MM
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class UdpAccount(Base):
    """Comptes UDP Request (customudp.site)."""

    __tablename__ = "udp_accounts"
    __table_args__ = (UniqueConstraint("username", "server_ip", name="uq_udp_user_ip"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_ip: Mapped[str] = mapped_column(String(64), index=True)
    udp_port: Mapped[str] = mapped_column(String(16), default="1")
    username: Mapped[str] = mapped_column(String(255), index=True)
    password: Mapped[str] = mapped_column(String(255))
    expiry: Mapped[str | None] = mapped_column(String(32), nullable=True)  # YYYY-MM-DD
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_remote: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ZivpnUdpAccount(Base):
    """Comptes UDP ZIVPN (customudp.site free-30-days-zivpn-udp-server-account)."""

    __tablename__ = "zivpn_udp_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_ip: Mapped[str] = mapped_column(String(64), nullable=False)
    username: Mapped[str] = mapped_column(String(255), nullable=False, default="zivpn")
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    expiry: Mapped[str | None] = mapped_column(String(32), nullable=True)
    duration_days: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("server_ip", "password", name="uq_zivpn_udp_ip_pass"),
        Index("ix_zivpn_udp_active", "is_active", "expiry", "use_count"),
    )
class UserActivityLog(Base):
    """Journal chronologique des actions utilisateur (diag support)."""
    __tablename__ = "user_activity_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    action: Mapped[str] = mapped_column(String(128), index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

class ScrapeChannel(Base):
    __tablename__ = "scrape_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    added_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    mode: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OrangeFile(Base):
    __tablename__ = "orange_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    channel: Mapped[str] = mapped_column(String(128), index=True)
    post_id: Mapped[int] = mapped_column(BigInteger, index=True)
    source_url: Mapped[str] = mapped_column(Text, default="")
    file_type: Mapped[str] = mapped_column(String(16), index=True)
    filename: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content: Mapped[str] = mapped_column(Text)
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Date/heure du message Telegram (UTC) et expiration = posted_at + 4h30
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    expire_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class OrangeAdminConfig(Base):
    """Paramètres Orange saisis par admin (prioritaires sur le scraping)."""

    __tablename__ = "orange_admin_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vless_id: Mapped[str] = mapped_column(String(128), nullable=False)
    server_name: Mapped[str] = mapped_column(String(512), nullable=False)
    host: Mapped[str] = mapped_column(String(512), nullable=False)
    path: Mapped[str] = mapped_column(String(1024), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class PremiumPlusAccount(Base):
    """Premium Plus : quotas Orange élevés (distinct du Premium classique)."""

    __tablename__ = "premium_plus_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    created_by: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OrangeQuotaEvent(Base):
    """Chaque génération Orange (bouton) pour quota glissant 7 jours."""

    __tablename__ = "orange_quota_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    source: Mapped[str] = mapped_column(String(32), default="unknown")  # admin_template|scrape
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
