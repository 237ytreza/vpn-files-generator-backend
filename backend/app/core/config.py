import os
from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    DATABASE_URL: str
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    EMAIL_CODE_EXPIRE_MINUTES: int = 10
    PASSWORD_RESET_EXPIRE_MINUTES: int = 15
    # Brevo (transactional email) — sans clé, les e-mails échouent et sont journalisés
    BREVO_API_KEY: str = ""
    BREVO_FROM_EMAIL: str = ""
    BREVO_FROM_NAME: str = "VPN Files Generator"
    # Anciennes variables SendGrid (ignorées ; conservées pour ne pas casser un .env existant)
    SENDGRID_API_KEY: str = ""
    SENDGRID_FROM_EMAIL: str = ""
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8080"
    ADMIN_EMAILS: str = "admin@votredomaine.com"
    DEFAULT_DAILY_QUOTA: int = 1
    PREMIUM_DAILY_QUOTA: int = 10
    SSH_DB_KEY: str = ""  # clé Fernet du bot (mots de passe SSH)
    # Vercel : seul /tmp est accessible en écriture (et il est éphémère).
    OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", "/tmp/output")
    STORAGE_DAYS: int = 7

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def admin_emails_list(self) -> List[str]:
        return [email.strip().lower() for email in self.ADMIN_EMAILS.split(",") if email.strip()]

    class Config:
        env_file = ".env"

settings = Settings()
