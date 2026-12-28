-- Orange 2 : comptes et livraisons. Idempotent. À exécuter dans Supabase > SQL Editor.
CREATE TABLE IF NOT EXISTS orange2_accounts (
    id                 SERIAL PRIMARY KEY,
    domain             VARCHAR(255) NOT NULL,
    ssh_host           VARCHAR(64)  NOT NULL DEFAULT '18.64.211.67',
    ssh_port           VARCHAR(8)   NOT NULL DEFAULT '80',
    username           VARCHAR(128) NOT NULL,
    password_encrypted TEXT         NOT NULL,
    expires_at         TIMESTAMP    NOT NULL,
    is_active          BOOLEAN      NOT NULL DEFAULT TRUE,
    verified_at        TIMESTAMP,
    source             VARCHAR(32)  NOT NULL DEFAULT 'manual',
    created_by         BIGINT,
    created_at         TIMESTAMP    NOT NULL DEFAULT (now() AT TIME ZONE 'utc')
);
CREATE INDEX IF NOT EXISTS ix_orange2_accounts_expires_at ON orange2_accounts (expires_at);

CREATE TABLE IF NOT EXISTS orange2_deliveries (
    id              SERIAL PRIMARY KEY,
    telegram_id     BIGINT       NOT NULL,
    account_id      INTEGER      NOT NULL,
    vpn_type        VARCHAR(16)  NOT NULL CHECK (vpn_type IN ('netmod', 'darktunnel')),
    plan            VARCHAR(16)  NOT NULL CHECK (plan IN ('free', 'premium', 'premiumplus')),
    status          VARCHAR(16)  NOT NULL CHECK (status IN ('reserved', 'confirmed', 'released', 'uncertain')),
    request_key     VARCHAR(128) NOT NULL,
    reserved_at     TIMESTAMP    NOT NULL DEFAULT (now() AT TIME ZONE 'utc'),
    confirmed_at    TIMESTAMP,
    file_expires_at TIMESTAMP,
    error           TEXT,
    CONSTRAINT uq_orange2_deliveries_request_key UNIQUE (request_key)
);
CREATE INDEX IF NOT EXISTS ix_orange2_deliveries_account_id ON orange2_deliveries (account_id);
CREATE INDEX IF NOT EXISTS ix_orange2_deliveries_status ON orange2_deliveries (status);
CREATE INDEX IF NOT EXISTS ix_orange2_deliveries_user_window ON orange2_deliveries (telegram_id, reserved_at);

-- Tables exposées par l'API Supabase : verrouiller l'accès public.
-- Le bot se connecte avec DATABASE_URL (rôle propriétaire) et n'est pas concerné.
ALTER TABLE orange2_accounts   ENABLE ROW LEVEL SECURITY;
ALTER TABLE orange2_deliveries ENABLE ROW LEVEL SECURITY;
