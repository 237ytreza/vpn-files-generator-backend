import bcrypt
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Dict, Tuple
import secrets
import hashlib
from app.core.config import settings
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()
def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())
def validate_password(password: str) -> Tuple[bool, str]:
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter"
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter"
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one number"
    return True, ""
def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": datetime.utcnow(), "type": "access"})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "iat": datetime.utcnow(), "type": "refresh"})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
def generate_verification_code() -> str:
    return ''.join([str(secrets.randbelow(10)) for _ in range(6)])
def hash_code(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()
def verify_code(plain: str, hashed: str) -> bool:
    return hash_code(plain) == hashed
def generate_reset_token() -> str:
    return secrets.token_urlsafe(48)
def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
def verify_token(token: str, expected_type: str = "access") -> dict | None:
    """Décode un JWT et vérifie son type (access/refresh). Retourne None si invalide."""
    try:
        payload = decode_token(token)
    except JWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    return payload
