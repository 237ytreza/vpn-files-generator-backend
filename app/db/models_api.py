from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Date, Text, ForeignKey,
    UniqueConstraint, BigInteger
)
from sqlalchemy.sql import func
from app.db.session import Base

# --- Modèles Utilisateurs & Sessions App ---
class AppUser(Base):
    __tablename__ = "app_users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(Text, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    is_banned = Column(Boolean, default=False, nullable=False)
    daily_quota = Column(Integer, default=1, nullable=False)
    diamonds = Column(Integer, default=0, nullable=False)
    stars = Column(Integer, default=0, nullable=False)
    theme_preference = Column(String(20), default='system')
    language = Column(String(10), default='fr')
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class EmailVerificationCode(Base):
    __tablename__ = "email_verification_codes"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), nullable=False, index=True)
    code_hash = Column(String(64), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AppSession(Base):
    __tablename__ = "app_sessions"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False, index=True)
    refresh_token_hash = Column(String(64), unique=True, nullable=False)
    device_identifier = Column(String(255))
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_used_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)

class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False)
    token_hash = Column(String(64), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    used_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AppQuotaUsage(Base):
    __tablename__ = "app_quota_usage"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False)
    usage_date = Column(Date, nullable=False)
    count = Column(Integer, default=0)
    __table_args__ = (UniqueConstraint('app_user_id', 'usage_date', name='uq_app_user_date'),)

class AppPremiumAccount(Base):
    __tablename__ = "app_premium_accounts"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AppPremiumPlusAccount(Base):
    __tablename__ = "app_premium_plus_accounts"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AppGenerationHistory(Base):
    __tablename__ = "app_generation_history"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False, index=True)
    vpn_type = Column(String(32), nullable=False)
    country = Column(String(128), nullable=False)
    network = Column(String(128), nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    file_size = Column(Integer, default=0)
    sha256 = Column(String(64), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AppOrangeQuotaEvent(Base):
    __tablename__ = "app_orange_quota_events"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

class AppWheelSpin(Base):
    """État roue par semaine ISO : 1 tour gratuit + tours bonus (étoiles)."""
    __tablename__ = "app_wheel_spins"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False, index=True)
    iso_week = Column(String(16), nullable=False, index=True)
    diamonds_won = Column(Integer, default=0, nullable=False)  # dernier tirage
    stars_won = Column(Integer, default=0, nullable=False)
    extra_count = Column(Integer, default=0, nullable=False)  # tours bonus utilisés
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint('app_user_id', 'iso_week', name='uq_wheel_user_week'),)

class AppDiamondLedger(Base):
    """Historique des mouvements de diamants (achat admin, roue, dépense produit)."""
    __tablename__ = "app_diamond_ledger"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey('app_users.id'), nullable=False, index=True)
    delta = Column(Integer, nullable=False)
    reason = Column(String(64), nullable=False)
    note = Column(String(255), default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# --- Tables Partagées avec le Bot Telegram ---
class SSHAccount(Base):
    __tablename__ = "ssh_accounts"
    id = Column(Integer, primary_key=True)
    provider = Column(String(64), index=True)
    country = Column(String(128), nullable=True, index=True)
    region = Column(String(32), nullable=True)
    host = Column(String(255))
    ssh_port = Column(String(16), default="22")
    ssh_ssl_port = Column(String(16), default="443")
    username = Column(String(255))
    password_encrypted = Column(Text)
    is_active = Column(Boolean, default=True)
    use_count = Column(Integer, default=0)

class UDPAccount(Base):
    __tablename__ = "udp_accounts"
    id = Column(Integer, primary_key=True)
    server_address = Column(String(255))
    udp_port = Column(String(16), default="53")
    auth_credentials = Column(Text)
    is_active = Column(Boolean, default=True)

class ZIVPNUDPAccount(Base):
    __tablename__ = "zivpn_udp_accounts"
    id = Column(Integer, primary_key=True)
    host = Column(String(255))
    port = Column(Integer, default=53)
    username = Column(String(255))
    password = Column(String(255))
    is_active = Column(Boolean, default=True)

class OrangeAdminConfig(Base):
    """Table du bot (scripts/orange_admin_configs.sql) : prioritaire sur le scraping."""
    __tablename__ = "orange_admin_configs"
    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    vless_id = Column(String(128), nullable=False)
    server_name = Column(String(512), nullable=False)
    host = Column(String(512), nullable=False)
    path = Column(String(1024), nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    use_count = Column(Integer, nullable=False, default=0)

class OrangeFile(Base):
    """Table du bot (sql/orange_tables.sql) : fichiers Orange déjà prêts (expire_at = posted_at + 4h30)."""
    __tablename__ = "orange_files"
    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    channel = Column(String(128), index=True)
    post_id = Column(BigInteger, index=True)
    source_url = Column(Text, default="")
    file_type = Column(String(16), index=True)
    filename = Column(String(512))
    content = Column(Text)
    file_size = Column(Integer)
    posted_at = Column(DateTime(timezone=True))
    expire_at = Column(DateTime(timezone=True), index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class BotSetting(Base):
    __tablename__ = "bot_settings"
    key = Column(String(64), primary_key=True)
    value = Column(Text, default="")
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class DevPayload(Base):
    __tablename__ = "dev_payloads"
    id = Column(Integer, primary_key=True)
    pays = Column(String(128), index=True)
    reseau = Column(String(128), index=True)
    quantite_mo = Column(Integer, default=0)
    payload = Column(Text)

class DevSNI(Base):
    __tablename__ = "dev_snis"
    id = Column(Integer, primary_key=True)
    pays = Column(String(128), index=True)
    reseau = Column(String(128), index=True)
    sni = Column(String(255))


# --- Orange 2 (aligné bot : orange2_accounts / deliveries) ---
class Orange2Account(Base):
    __tablename__ = "orange2_accounts"
    id = Column(Integer, primary_key=True, index=True)
    domain = Column(String(255), nullable=False)
    ssh_host = Column(String(64), default="18.64.211.67")
    ssh_port = Column(String(8), default="80")
    username = Column(String(128), nullable=False)
    password_encrypted = Column(Text, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    source = Column(String(32), default="manual")
    created_by = Column(BigInteger, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Orange2Delivery(Base):
    __tablename__ = "orange2_deliveries"
    id = Column(Integer, primary_key=True, index=True)
    app_user_id = Column(Integer, ForeignKey("app_users.id"), nullable=True, index=True)
    telegram_id = Column(BigInteger, nullable=True, index=True)
    account_id = Column(Integer, nullable=False, index=True)
    vpn_type = Column(String(16), nullable=False)
    plan = Column(String(16), nullable=False)
    status = Column(String(16), nullable=False, index=True)
    request_key = Column(String(128), unique=True, nullable=False)
    reserved_at = Column(DateTime(timezone=True), server_default=func.now())
