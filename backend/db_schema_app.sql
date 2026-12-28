-- VPN Files Generator v3 : tables de l'app/site (à lancer une fois dans le SQL Editor Supabase)
-- Les tables du bot (ssh_accounts, orange_files, bot_settings, dev_payloads, dev_snis, ...) ne sont PAS modifiées.
-- RLS activée sans politique : seul le serveur (DATABASE_URL) accède à ces tables.

CREATE TABLE IF NOT EXISTS app_users (
	id SERIAL NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash TEXT NOT NULL, 
	is_verified BOOLEAN NOT NULL, 
	is_banned BOOLEAN NOT NULL, 
	daily_quota INTEGER NOT NULL, 
	theme_preference VARCHAR(20), 
	language VARCHAR(10), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	updated_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_app_users_email ON app_users (email);
CREATE INDEX IF NOT EXISTS ix_app_users_id ON app_users (id);
ALTER TABLE app_users ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS email_verification_codes (
	id SERIAL NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	code_hash VARCHAR(64) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	attempts INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	PRIMARY KEY (id)
);
CREATE INDEX IF NOT EXISTS ix_email_verification_codes_email ON email_verification_codes (email);
CREATE INDEX IF NOT EXISTS ix_email_verification_codes_expires_at ON email_verification_codes (expires_at);
CREATE INDEX IF NOT EXISTS ix_email_verification_codes_id ON email_verification_codes (id);
ALTER TABLE email_verification_codes ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS app_generation_history (
	id SERIAL NOT NULL, 
	app_user_id INTEGER NOT NULL, 
	vpn_type VARCHAR(32) NOT NULL, 
	country VARCHAR(128) NOT NULL, 
	network VARCHAR(128) NOT NULL, 
	filename VARCHAR(255) NOT NULL, 
	file_path VARCHAR(512) NOT NULL, 
	file_size INTEGER, 
	sha256 VARCHAR(64), 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	PRIMARY KEY (id), 
	FOREIGN KEY(app_user_id) REFERENCES app_users (id)
);
CREATE INDEX IF NOT EXISTS ix_app_generation_history_app_user_id ON app_generation_history (app_user_id);
CREATE INDEX IF NOT EXISTS ix_app_generation_history_expires_at ON app_generation_history (expires_at);
CREATE INDEX IF NOT EXISTS ix_app_generation_history_id ON app_generation_history (id);
ALTER TABLE app_generation_history ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS app_orange_quota_events (
	id SERIAL NOT NULL, 
	app_user_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	PRIMARY KEY (id), 
	FOREIGN KEY(app_user_id) REFERENCES app_users (id)
);
CREATE INDEX IF NOT EXISTS ix_app_orange_quota_events_app_user_id ON app_orange_quota_events (app_user_id);
CREATE INDEX IF NOT EXISTS ix_app_orange_quota_events_created_at ON app_orange_quota_events (created_at);
CREATE INDEX IF NOT EXISTS ix_app_orange_quota_events_id ON app_orange_quota_events (id);
ALTER TABLE app_orange_quota_events ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS app_premium_accounts (
	id SERIAL NOT NULL, 
	app_user_id INTEGER NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	PRIMARY KEY (id), 
	UNIQUE (app_user_id), 
	FOREIGN KEY(app_user_id) REFERENCES app_users (id)
);
CREATE INDEX IF NOT EXISTS ix_app_premium_accounts_expires_at ON app_premium_accounts (expires_at);
CREATE INDEX IF NOT EXISTS ix_app_premium_accounts_id ON app_premium_accounts (id);
ALTER TABLE app_premium_accounts ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS app_premium_plus_accounts (
	id SERIAL NOT NULL, 
	app_user_id INTEGER NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	PRIMARY KEY (id), 
	UNIQUE (app_user_id), 
	FOREIGN KEY(app_user_id) REFERENCES app_users (id)
);
CREATE INDEX IF NOT EXISTS ix_app_premium_plus_accounts_expires_at ON app_premium_plus_accounts (expires_at);
CREATE INDEX IF NOT EXISTS ix_app_premium_plus_accounts_id ON app_premium_plus_accounts (id);
ALTER TABLE app_premium_plus_accounts ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS app_quota_usage (
	id SERIAL NOT NULL, 
	app_user_id INTEGER NOT NULL, 
	usage_date DATE NOT NULL, 
	count INTEGER, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_app_user_date UNIQUE (app_user_id, usage_date), 
	FOREIGN KEY(app_user_id) REFERENCES app_users (id)
);
CREATE INDEX IF NOT EXISTS ix_app_quota_usage_id ON app_quota_usage (id);
ALTER TABLE app_quota_usage ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS app_sessions (
	id SERIAL NOT NULL, 
	app_user_id INTEGER NOT NULL, 
	refresh_token_hash VARCHAR(64) NOT NULL, 
	device_identifier VARCHAR(255), 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	last_used_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(app_user_id) REFERENCES app_users (id), 
	UNIQUE (refresh_token_hash)
);
CREATE INDEX IF NOT EXISTS ix_app_sessions_app_user_id ON app_sessions (app_user_id);
CREATE INDEX IF NOT EXISTS ix_app_sessions_id ON app_sessions (id);
ALTER TABLE app_sessions ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS password_reset_tokens (
	id SERIAL NOT NULL, 
	app_user_id INTEGER NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	used_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now(), 
	PRIMARY KEY (id), 
	FOREIGN KEY(app_user_id) REFERENCES app_users (id), 
	UNIQUE (token_hash)
);
CREATE INDEX IF NOT EXISTS ix_password_reset_tokens_expires_at ON password_reset_tokens (expires_at);
CREATE INDEX IF NOT EXISTS ix_password_reset_tokens_id ON password_reset_tokens (id);
ALTER TABLE password_reset_tokens ENABLE ROW LEVEL SECURITY;

