from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime
# Auth Schemas
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    language: str = 'en'
class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str
class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    device_identifier: Optional[str] = None
class RefreshRequest(BaseModel):
    refresh_token: str
class ForgotPasswordRequest(BaseModel):
    email: EmailStr
class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str
# User Schemas
class UserProfile(BaseModel):
    id: int
    email: str
    is_verified: bool
    is_premium: bool
    is_premium_plus: bool
    daily_quota: int
    diamonds: int = 0
    stars: int = 0
    theme_preference: str
    language: str
    created_at: datetime
    is_admin: bool = False
    class Config:
        from_attributes = True
class UpdatePasswordRequest(BaseModel):
    current_password: str
    new_password: str
class UpdateSettingsRequest(BaseModel):
    theme_preference: Optional[str] = None
    language: Optional[str] = None
# VPN Schemas
class VPNType(BaseModel):
    id: str
    display_name: str
    file_extension: str
    description: str
    requires_premium_plus: bool
class Country(BaseModel):
    name: str
    available_accounts: int
class Network(BaseModel):
    name: str
class GenerateRequest(BaseModel):
    vpn_type: str
    country: str
    network: str
    # Produit diamant optionnel : hat_no_expiry | orange_7 | orange_15 | orange_30
    diamond_product: Optional[str] = None
class GenerationResponse(BaseModel):
    id: int
    filename: str
    download_url: str
    expires_at: datetime
    # Contenu du fichier encodé en Base64 : le client l'enregistre directement
    # (téléchargement + cache local), sans second appel au serveur.
    content_base64: Optional[str] = None
    diamonds_spent: int = 0
    diamonds_remaining: Optional[int] = None
# Quota Schemas
class QuotaInfo(BaseModel):
    limit: int
    used: int
    remaining: int
    reset_at: datetime
    orange_limit: Optional[int] = None
    orange_used: Optional[int] = None
    orange_remaining: Optional[int] = None
    diamonds: int = 0
    stars: int = 0
    stars: int = 0
# Diamonds
class DiamondProduct(BaseModel):
    id: str
    label: str
    cost: int
    description: str
class WheelSpinResponse(BaseModel):
    diamonds_won: int
    balance: int
    already_used: bool
    message: str
# Premium Schemas
class PremiumInfo(BaseModel):
    is_premium: bool
    is_premium_plus: bool
    expires_at: Optional[datetime] = None
    days_remaining: Optional[int] = None
# Auth Response
class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    user: UserProfile