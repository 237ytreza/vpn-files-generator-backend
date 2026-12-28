from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import asyncio
from email_validator import validate_email, EmailNotValidError
from app.db.session import get_db
from app.db.models_api import AppUser, EmailVerificationCode, AppSession, PasswordResetToken
from app.api.schemas import (
    RegisterRequest, VerifyEmailRequest, LoginRequest, RefreshRequest,
    ForgotPasswordRequest, ResetPasswordRequest, AuthResponse, UserProfile
)
from app.core.security import (
    hash_password, verify_password, validate_password,
    create_access_token, create_refresh_token, decode_token,
    generate_verification_code, hash_code, verify_code,
    generate_reset_token, hash_token
)
from app.services.email_service import send_verification_code, send_password_reset
from app.api.dependencies import get_current_user
from app.core.config import settings
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
@router.post("/register")
async def register(request: RegisterRequest, db: Session = Depends(get_db)):
    # Validate email
    try:
        valid = validate_email(request.email)
        email = valid.email.lower()
    except EmailNotValidError:
        raise HTTPException(status_code=400, detail="Invalid email format")
    # Check if user exists
    if db.query(AppUser).filter(AppUser.email == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    # Validate password
    is_valid, error = validate_password(request.password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    # Create user
    user = AppUser(
        email=email,
        password_hash=hash_password(request.password),
        is_verified=False,
        language=request.language
    )
    db.add(user)
    db.commit()
    # Generate verification code
    code = generate_verification_code()
    verification = EmailVerificationCode(
        email=email,
        code_hash=hash_code(code),
        expires_at=datetime.utcnow() + timedelta(minutes=15)
    )
    db.add(verification)
    db.commit()
    # Send email
    asyncio.create_task(send_verification_code(email, code, request.language))
    return {"message": "Registration successful. Check your email for verification code.", "email": email}
@router.post("/verify-email")
async def verify_email(request: VerifyEmailRequest, db: Session = Depends(get_db)):
    email = request.email.lower()
    # Get verification code
    verification = db.query(EmailVerificationCode).filter(
        EmailVerificationCode.email == email,
        EmailVerificationCode.expires_at > datetime.utcnow()
    ).order_by(EmailVerificationCode.created_at.desc()).first()
    if not verification:
        raise HTTPException(status_code=400, detail="Invalid or expired code")
    # Check attempts
    if verification.attempts >= 5:
        raise HTTPException(status_code=400, detail="Too many attempts. Request a new code.")
    # Verify code
    if not verify_code(request.code, verification.code_hash):
        verification.attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid code")
    # Activate user
    user = db.query(AppUser).filter(AppUser.email == email).first()
    if user:
        user.is_verified = True
        db.delete(verification)
        db.commit()
    return {"message": "Email verified successfully"}
@router.post("/resend-verification")
async def resend_verification(email: str, db: Session = Depends(get_db)):
    email = email.lower()
    user = db.query(AppUser).filter(AppUser.email == email).first()
    if not user:
        return {"message": "If email exists, verification code sent"}
    if user.is_verified:
        raise HTTPException(status_code=400, detail="Email already verified")
    # Invalidate old codes
    db.query(EmailVerificationCode).filter(EmailVerificationCode.email == email).delete()
    # Generate new code
    code = generate_verification_code()
    verification = EmailVerificationCode(
        email=email,
        code_hash=hash_code(code),
        expires_at=datetime.utcnow() + timedelta(minutes=15)
    )
    db.add(verification)
    db.commit()
    asyncio.create_task(send_verification_code(email, code, user.language))
    return {"message": "Verification code sent"}
@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    email = request.email.lower()
    # Timing attack prevention
    await asyncio.sleep(0.2)
    user = db.query(AppUser).filter(AppUser.email == email).first()
    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")
    if user.is_banned:
        raise HTTPException(status_code=403, detail="Account is banned")
    # Check premium status
    from app.db.models_api import AppPremiumAccount, AppPremiumPlusAccount
    is_premium = db.query(AppPremiumAccount).filter(
        AppPremiumAccount.app_user_id == user.id,
        AppPremiumAccount.expires_at > datetime.utcnow()
    ).first() is not None
    is_premium_plus = db.query(AppPremiumPlusAccount).filter(
        AppPremiumPlusAccount.app_user_id == user.id,
        AppPremiumPlusAccount.expires_at > datetime.utcnow()
    ).first() is not None
    # Generate tokens
    token_data = {
        "sub": str(user.id),
        "user_id": user.id,
        "email": user.email,
        "is_premium": is_premium,
        "is_premium_plus": is_premium_plus
    }
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)
    # Create session
    session = AppSession(
        app_user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        device_identifier=request.device_identifier,
        expires_at=datetime.utcnow() + timedelta(days=7)
    )
    db.add(session)
    db.commit()
    user_profile = UserProfile(
        id=user.id,
        email=user.email,
        is_verified=user.is_verified,
        is_premium=is_premium,
        is_premium_plus=is_premium_plus,
        daily_quota=user.daily_quota,
        theme_preference=user.theme_preference,
        language=user.language,
        created_at=user.created_at,
        is_admin=user.email.strip().lower() in settings.admin_emails_list
    )
    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=user_profile
    )
@router.post("/refresh")
async def refresh(request: RefreshRequest, db: Session = Depends(get_db)):
    try:
        payload = decode_token(request.refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")
    except:
        raise HTTPException(status_code=401, detail="Invalid token")
    # Check session
    token_hash = hash_token(request.refresh_token)
    session = db.query(AppSession).filter(
        AppSession.refresh_token_hash == token_hash,
        AppSession.is_active == True,
        AppSession.expires_at > datetime.utcnow()
    ).first()
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    # Update session
    session.last_used_at = datetime.utcnow()
    db.commit()
    # Generate new access token
    access_token = create_access_token({
        "sub": str(payload["user_id"]),
        "user_id": payload["user_id"],
        "email": payload["email"],
        "is_premium": payload.get("is_premium", False),
        "is_premium_plus": payload.get("is_premium_plus", False)
    })
    return {"access_token": access_token}
@router.post("/logout")
async def logout(request: RefreshRequest, user: AppUser = Depends(get_current_user), db: Session = Depends(get_db)):
    token_hash = hash_token(request.refresh_token)
    session = db.query(AppSession).filter(
        AppSession.refresh_token_hash == token_hash,
        AppSession.app_user_id == user.id
    ).first()
    if session:
        session.is_active = False
        db.commit()
    return {"message": "Logged out successfully"}
@router.post("/forgot-password")
async def forgot_password(request: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = request.email.lower()
    user = db.query(AppUser).filter(AppUser.email == email).first()
    # Always return success to prevent email enumeration
    if user:
        token = generate_reset_token()
        reset = PasswordResetToken(
            app_user_id=user.id,
            token_hash=hash_token(token),
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        db.add(reset)
        db.commit()
        asyncio.create_task(send_password_reset(email, token, user.language))
    return {"message": "If email exists, password reset link sent"}
@router.post("/reset-password")
async def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = hash_token(request.token)
    reset = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == token_hash,
        PasswordResetToken.expires_at > datetime.utcnow(),
        PasswordResetToken.used_at == None
    ).first()
    if not reset:
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    # Validate password
    is_valid, error = validate_password(request.new_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    # Update password
    user = db.query(AppUser).filter(AppUser.id == reset.app_user_id).first()
    user.password_hash = hash_password(request.new_password)
    reset.used_at = datetime.utcnow()
    # Invalidate all sessions
    db.query(AppSession).filter(AppSession.app_user_id == user.id).update({"is_active": False})
    db.commit()
    return {"message": "Password reset successfully"}