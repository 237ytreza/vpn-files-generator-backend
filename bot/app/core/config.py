from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""
    admin_ids: str = ""
    bot_username: str = ""
    webapp_url: str = ""
    webapp_secret: str = ""
    session_secret: str = ""
    database_url: str = "sqlite+aiosqlite:///./data/bot.db"
    template_dir: Path = Path("./data/templates")
    params_dir: Path = Path("./params")
    output_dir: Path = Path("./data/generated")
    backup_dir: Path = Path("./data/backups")
    log_dir: Path = Path("./data/logs")
    default_daily_quota: int = 1
    default_expiry_days: int = 2
    premium_daily_quota: int = 10
    premium_expiry_days: int = 4
    rate_limit_per_user_per_minute: int = 30
    webhook_max_body_bytes: int = 64 * 1024
    cron_secret: str = ""
    ssh_provider_url: str = ""
    ssh_provider_password: str = ""
    ssh_account_output: Path = Path("./data/generated/details_compte.txt")
    ssh_db_key: str = ""
    ssh_renewal_hours: int = 72
    ssh_account_lifetime_hours: int = 96
    ssh_renewal_hour: int = 2
    ssh_renewal_minute: int = 0
    ssh_timezone: str = "UTC"
    ssh_creator_script: Path = Path("./create-ssh-account.py")
    ssh_targets_file: Path = Path("./config/ssh-targets.json")
    ssh_accounts_per_url: int = 3
    ssh_max_attempts_per_account: int = 3
    ehi_template_path: Path = Path("./http injector final/template-ehi.json")
    darktunnel_template_path: Path = Path("./dark tunnel final/template-darktunnel.json")
    netmod_template_path: Path = Path("./netmod final/template-netmod.json")
    hat_templates_dir: Path = Path("./ha tunnel final/templates")
    socksip_ssh_template_path: Path = Path("./socksip final/template_ssh.json")
    socksip_udp_template_path: Path = Path("./socksip final/template_udp.json")
    zivpn_template_path: Path = Path("./zivpn final/template.json")
    npvt_template_path: Path = Path("./npv tunnel final/template.npvt")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False)

    @property
    def admin_id_set(self) -> set[int]:
        return {int(value.strip()) for value in self.admin_ids.split(",") if value.strip().isdigit()}

    def ensure_runtime_dirs(self) -> None:
        for directory in (self.output_dir, self.backup_dir, self.log_dir):
            try:
                directory.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass


settings = Settings()
