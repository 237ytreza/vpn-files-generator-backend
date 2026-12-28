from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.db.session import get_db
from app.db.models_api import AppUser, AppPremiumAccount, AppPremiumPlusAccount, AppQuotaUsage
from app.api.schemas import UserProfile, UpdatePasswordRequest, UpdateSettingsRequest, QuotaInfo, PremiumInfo
from pydantic import BaseModel
class WheelSpinRequest(BaseModel):
    use_extra: bool = False
from app.api.dependencies import get_verified_user
from app.core.security import verify_password, hash_password, validate_password
from app.core.config import settings
router = APIRouter(prefix="/api/v1/user", tags=["user"])
@router.get("/profile", response_model=UserProfile)
async def get_profile(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    is_premium = db.query(AppPremiumAccount).filter(
        AppPremiumAccount.app_user_id == user.id,
        AppPremiumAccount.expires_at > datetime.now(timezone.utc)
    ).first() is not None
    is_premium_plus = db.query(AppPremiumPlusAccount).filter(
        AppPremiumPlusAccount.app_user_id == user.id,
        AppPremiumPlusAccount.expires_at > datetime.now(timezone.utc)
    ).first() is not None
    return UserProfile(
        id=user.id,
        email=user.email,
        is_verified=user.is_verified,
        is_premium=is_premium,
        is_premium_plus=is_premium_plus,
        daily_quota=user.daily_quota,
        diamonds=int(getattr(user, "diamonds", 0) or 0),
        stars=int(getattr(user, "stars", 0) or 0),
        theme_preference=user.theme_preference,
        language=user.language,
        created_at=user.created_at,
        is_admin=user.email.strip().lower() in settings.admin_emails_list
    )
@router.put("/profile/password")
async def update_password(
    request: UpdatePasswordRequest,
    user: AppUser = Depends(get_verified_user),
    db: Session = Depends(get_db)
):
    if not verify_password(request.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    is_valid, error = validate_password(request.new_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    user.password_hash = hash_password(request.new_password)
    db.commit()
    return {"message": "Password updated successfully"}
@router.put("/profile/settings", response_model=UserProfile)
async def update_settings(
    request: UpdateSettingsRequest,
    user: AppUser = Depends(get_verified_user),
    db: Session = Depends(get_db)
):
    if request.theme_preference:
        user.theme_preference = request.theme_preference
    if request.language:
        user.language = request.language
    db.commit()
    db.refresh(user)
    is_premium = db.query(AppPremiumAccount).filter(
        AppPremiumAccount.app_user_id == user.id,
        AppPremiumAccount.expires_at > datetime.now(timezone.utc)
    ).first() is not None
    is_premium_plus = db.query(AppPremiumPlusAccount).filter(
        AppPremiumPlusAccount.app_user_id == user.id,
        AppPremiumPlusAccount.expires_at > datetime.now(timezone.utc)
    ).first() is not None
    return UserProfile(
        id=user.id,
        email=user.email,
        is_verified=user.is_verified,
        is_premium=is_premium,
        is_premium_plus=is_premium_plus,
        daily_quota=user.daily_quota,
        diamonds=int(getattr(user, "diamonds", 0) or 0),
        stars=int(getattr(user, "stars", 0) or 0),
        theme_preference=user.theme_preference,
        language=user.language,
        created_at=user.created_at,
        is_admin=user.email.strip().lower() in settings.admin_emails_list
    )
@router.get("/quota", response_model=QuotaInfo)
async def get_quota(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    from datetime import date, time, timedelta
    today = date.today()
    usage = db.query(AppQuotaUsage).filter(
        AppQuotaUsage.app_user_id == user.id,
        AppQuotaUsage.usage_date == today
    ).first()
    used = usage.count if usage else 0
    is_premium = db.query(AppPremiumAccount).filter(
        AppPremiumAccount.app_user_id == user.id,
        AppPremiumAccount.expires_at > datetime.now(timezone.utc)
    ).first() is not None
    limit = settings.PREMIUM_DAILY_QUOTA if is_premium else settings.DEFAULT_DAILY_QUOTA
    remaining = max(0, limit - used)
    reset_at = datetime.combine(today + timedelta(days=1), time.min)
    return QuotaInfo(
        limit=limit,
        used=used,
        remaining=remaining,
        reset_at=reset_at,
        diamonds=int(getattr(user, "diamonds", 0) or 0),
        stars=int(getattr(user, "stars", 0) or 0),
    )

@router.get("/diamonds/products")
async def diamond_products(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    from app.services.diamonds import list_products
    return list_products(db)

@router.get("/diamonds/wheel")
async def diamond_wheel_status(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    from app.services.diamonds import wheel_status
    return wheel_status(db, user)

@router.post("/diamonds/wheel")
async def diamond_wheel(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db), use_extra: bool = False):
    from app.services.diamonds import spin_wheel
    from fastapi import Body
    return spin_wheel(db, user, use_extra=use_extra)
@router.get("/premium", response_model=PremiumInfo)
async def get_premium(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    premium = db.query(AppPremiumAccount).filter(
        AppPremiumAccount.app_user_id == user.id,
        AppPremiumAccount.expires_at > datetime.now(timezone.utc)
    ).first()
    premium_plus = db.query(AppPremiumPlusAccount).filter(
        AppPremiumPlusAccount.app_user_id == user.id,
        AppPremiumPlusAccount.expires_at > datetime.now(timezone.utc)
    ).first()
    if premium:
        days_remaining = ((premium.expires_at if premium.expires_at.tzinfo else premium.expires_at.replace(tzinfo=timezone.utc)) - datetime.now(timezone.utc)).days
        return PremiumInfo(
            is_premium=True,
            is_premium_plus=premium_plus is not None,
            expires_at=premium.expires_at,
            days_remaining=days_remaining
        )
    return PremiumInfo(is_premium=False, is_premium_plus=False)