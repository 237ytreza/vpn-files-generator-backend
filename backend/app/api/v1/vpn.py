import base64
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import List

from app.db.session import get_db
from app.db.models_api import (
    AppUser, AppPremiumAccount, AppPremiumPlusAccount,
    AppQuotaUsage, AppGenerationHistory, AppOrangeQuotaEvent
)
from app.api.schemas import VPNType, Country, Network, GenerateRequest, GenerationResponse
from app.api.dependencies import get_verified_user
from app.core.config import settings
from app.core.security import verify_token
from app.services.vpn_service import get_vpn_types, get_countries, get_networks
from app.services.generator_engine import GeneratorEngine, get_int_setting, OrangeUnavailable

router = APIRouter(prefix="/api/v1/vpn", tags=["vpn"])


def _plans(db: Session, user: AppUser):
    now = datetime.utcnow()
    is_premium = db.query(AppPremiumAccount).filter(
        AppPremiumAccount.app_user_id == user.id, AppPremiumAccount.expires_at > now
    ).first() is not None
    is_plus = db.query(AppPremiumPlusAccount).filter(
        AppPremiumPlusAccount.app_user_id == user.id, AppPremiumPlusAccount.expires_at > now
    ).first() is not None
    return is_premium, is_plus


def _is_admin(user: AppUser) -> bool:
    return user.email.strip().lower() in settings.admin_emails_list


@router.get("/types", response_model=List[VPNType])
async def list_vpn_types(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    _, is_plus = _plans(db, user)
    return get_vpn_types(is_plus or _is_admin(user))


@router.get("/countries", response_model=List[Country])
async def list_countries(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    return get_countries(db)


@router.get("/networks", response_model=List[Network])
async def list_networks(country: str, user: AppUser = Depends(get_verified_user)):
    return get_networks(country)


@router.post("/generate", response_model=GenerationResponse)
async def generate_vpn(
    request: GenerateRequest,
    user: AppUser = Depends(get_verified_user),
    db: Session = Depends(get_db)
):
    from app.services.diamonds import resolve_product, spend, balance as diamond_balance

    now = datetime.utcnow()
    is_premium, is_premium_plus = _plans(db, user)
    admin = _is_admin(user)
    product = resolve_product(request.diamond_product, db)
    force_days = product["force_days"] if product else None
    diamonds_spent = 0
    vpn_type = (product["vpn_type"] if product else request.vpn_type).lower()

    if product:
        if product["vpn_type"] != request.vpn_type.lower() and request.vpn_type.lower() not in (product["vpn_type"], ""):
            # Le client peut envoyer le type produit ; on force le type du catalogue diamant
            vpn_type = product["vpn_type"]
        try:
            spend(db, user, product["cost"], "product", product["id"])
            diamonds_spent = product["cost"]
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Diamants insuffisants ({diamond_balance(user)} / {product['cost']})",
            )
    else:
        if vpn_type == "zivpn" and not (is_premium_plus or admin):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ZIVPN est réservé au Premium Plus")

    daily = None
    if not product:
        if vpn_type == "orange":
            # Quota glissant 7 jours (réglages /setorangequota du bot) ; admins illimités
            if not admin:
                used = db.query(AppOrangeQuotaEvent).filter(
                    AppOrangeQuotaEvent.app_user_id == user.id,
                    AppOrangeQuotaEvent.created_at >= now - timedelta(days=7)
                ).count()
                if is_premium_plus:
                    limit = get_int_setting(db, "orange_quota_premiumplus", 21)
                elif is_premium:
                    limit = get_int_setting(db, "orange_quota_premium", 3)
                else:
                    limit = get_int_setting(db, "orange_quota_free", 1)
                if used >= limit:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail=f"Quota Orange hebdomadaire atteint ({used}/{limit} sur 7 jours)"
                    )
        else:
            # Quota journalier (réglages /setquota du bot)
            today = date.today()
            daily = db.query(AppQuotaUsage).filter(
                AppQuotaUsage.app_user_id == user.id, AppQuotaUsage.usage_date == today
            ).first()
            if not daily:
                daily = AppQuotaUsage(app_user_id=user.id, usage_date=today, count=0)
                db.add(daily)
            if is_premium or is_premium_plus:
                max_daily = get_int_setting(db, "quota_premium", settings.PREMIUM_DAILY_QUOTA)
            else:
                max_daily = max(user.daily_quota or 0, get_int_setting(db, "quota_free", settings.DEFAULT_DAILY_QUOTA))
            if not admin and (daily.count or 0) >= max_daily:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Quota journalier atteint ({daily.count}/{max_daily})"
                )

    # Génération réelle (le quota / diamants ne sont confirmés qu'en cas de succès)
    try:
        result = GeneratorEngine.generate(
            db=db, user=user, vpn_type=vpn_type, country=request.country, network=request.network,
            is_premium=is_premium or is_premium_plus, is_premium_plus=is_premium_plus, is_admin=admin,
            force_days=force_days,
        )
    except OrangeUnavailable as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Génération impossible : {exc}")

    if not product:
        if vpn_type == "orange":
            db.add(AppOrangeQuotaEvent(app_user_id=user.id))
        elif daily is not None:
            daily.count = (daily.count or 0) + 1

    history = AppGenerationHistory(
        app_user_id=user.id,
        vpn_type=vpn_type,
        country=request.country,
        network=request.network,
        filename=result["filename"],
        file_path=result["file_path"],
        file_size=result["file_size"],
        sha256=result["sha256"],
        expires_at=result["expires_at"]
    )
    db.add(history)
    db.commit()
    db.refresh(history)

    # Serverless (Vercel) : /tmp est éphémère, le fichier est donc renvoyé
    # directement en Base64 pour que le client l'enregistre et le garde en cache.
    content_b64 = None
    try:
        content_b64 = base64.b64encode(Path(result["file_path"]).read_bytes()).decode("ascii")
    except OSError:
        content_b64 = None

    return GenerationResponse(
        id=history.id,
        filename=history.filename,
        download_url=f"/api/v1/vpn/download/{history.id}",
        expires_at=history.expires_at,
        content_base64=content_b64,
        diamonds_spent=diamonds_spent,
        diamonds_remaining=diamond_balance(user),
    )


@router.get("/download/{generation_id}")
async def download_vpn_file(
    generation_id: int,
    request: Request,
    token: str | None = None,
    db: Session = Depends(get_db)
):
    # Le navigateur (lien direct) passe ?token=..., l'app passe l'en-tête Bearer.
    raw = token
    auth = request.headers.get("authorization", "")
    if not raw and auth.lower().startswith("bearer "):
        raw = auth[7:].strip()
    payload = verify_token(raw, "access") if raw else None
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalide ou expiré")
    user = db.query(AppUser).filter(AppUser.id == int(payload.get("sub") or payload.get("user_id"))).first()
    if not user or user.is_banned:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utilisateur introuvable ou banni")
    if not user.is_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Veuillez vérifier votre email")

    entry = db.query(AppGenerationHistory).filter(
        AppGenerationHistory.id == generation_id,
        AppGenerationHistory.app_user_id == user.id
    ).first()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier introuvable")

    exp = entry.expires_at if entry.expires_at.tzinfo else entry.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Fichier expiré (+7 jours)")

    file_p = Path(entry.file_path)
    if not file_p.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fichier absent du serveur : utilisez la copie gardée sur votre appareil (Historique)"
        )

    return FileResponse(path=str(file_p), filename=entry.filename, media_type="application/octet-stream")


@router.get("/history")
async def list_history(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    items = db.query(AppGenerationHistory).filter(
        AppGenerationHistory.app_user_id == user.id
    ).order_by(AppGenerationHistory.created_at.desc()).limit(50).all()
    return [
        {
            "id": it.id,
            "filename": it.filename,
            "vpn_type": it.vpn_type,
            "country": it.country,
            "network": it.network,
            "download_url": f"/api/v1/vpn/download/{it.id}",
            "expires_at": it.expires_at,
            "created_at": it.created_at
        }
        for it in items
    ]
