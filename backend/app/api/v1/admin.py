"""Commandes admin du bot, exposées à l'app/site (/api/v1/admin/*).

Elles écrivent dans les MÊMES tables que le bot : un réglage fait ici est visible
dans le bot et inversement.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Optional

from app.db.session import get_db
from app.db.models_api import (
    AppUser, AppPremiumAccount, AppPremiumPlusAccount,
    BotSetting, OrangeAdminConfig, DevPayload, DevSNI
)
from app.api.dependencies import get_admin_user

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

DEFAULT_ORANGE_EXPIRY_MINUTES = 240  # même défaut que /addorange


class SetPremiumRequest(BaseModel):
    email: str
    plan: str  # "premium" | "premium_plus" | "free"
    duration_days: int = 30

class SettingUpdateRequest(BaseModel):
    key: str
    value: str

class OrangeConfigRequest(BaseModel):
    """Equivalent de /addorange id=… serverName=… Host=… path=… expiry=<minutes>"""
    vless_id: str
    server_name: str
    host: str
    path: str
    expiry_minutes: int = DEFAULT_ORANGE_EXPIRY_MINUTES

class DevPayloadRequest(BaseModel):
    pays: str
    reseau: str
    payload: str
    quantite_mo: int = 0

class DevSNIRequest(BaseModel):
    pays: str
    reseau: str
    sni: str


@router.post("/set-premium")
async def set_premium_status(req: SetPremiumRequest, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    if req.plan not in ("premium", "premium_plus", "free"):
        raise HTTPException(status_code=400, detail="plan doit être premium, premium_plus ou free")
    target = db.query(AppUser).filter(AppUser.email == req.email.strip().lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="Utilisateur cible introuvable")
    db.query(AppPremiumAccount).filter(AppPremiumAccount.app_user_id == target.id).delete()
    db.query(AppPremiumPlusAccount).filter(AppPremiumPlusAccount.app_user_id == target.id).delete()
    expires = datetime.utcnow() + timedelta(days=req.duration_days)
    if req.plan == "premium":
        db.add(AppPremiumAccount(app_user_id=target.id, expires_at=expires))
    elif req.plan == "premium_plus":
        db.add(AppPremiumPlusAccount(app_user_id=target.id, expires_at=expires))
    db.commit()
    return {"message": f"Statut {req.plan} attribué à {req.email} pour {req.duration_days} jours"}


class GrantDiamondsRequest(BaseModel):
    email: str
    amount: int
    note: str = "achat admin"


@router.post("/grant-diamonds")
async def grant_diamonds(req: GrantDiamondsRequest, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    """Crédit principal des diamants : vente manuelle par admin / développeur."""
    if req.amount == 0:
        raise HTTPException(status_code=400, detail="amount ne peut pas être 0")
    if abs(req.amount) > 10_000:
        raise HTTPException(status_code=400, detail="amount hors plage")
    target = db.query(AppUser).filter(AppUser.email == req.email.strip().lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="Utilisateur cible introuvable")
    from app.services.diamonds import credit, balance
    new_balance = credit(db, target, req.amount, "admin_grant", req.note or "achat admin")
    db.commit()
    return {
        "email": target.email,
        "delta": req.amount,
        "diamonds": new_balance,
        "message": f"{req.amount:+d} diamant(s) pour {target.email} (solde {new_balance})",
    }


# --- Réglages (/mess, /filemess, /setquota, /setorangequota, /setdays ...) -> table bot_settings ---
@router.get("/settings")
async def list_settings(admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    return db.query(BotSetting).all()

@router.put("/settings")
async def update_setting(req: SettingUpdateRequest, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    row = db.query(BotSetting).filter(BotSetting.key == req.key).first()
    if not row:
        db.add(BotSetting(key=req.key, value=req.value))
    else:
        row.value = req.value
    db.commit()
    return {"key": req.key, "value": req.value, "updated": True}


# --- Orange (/addorange, /listorange, /delorange) -> table orange_admin_configs ---
@router.get("/orange")
async def list_orange_configs(admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    from datetime import timezone
    now = datetime.now(timezone.utc)
    _aware = lambda d: d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    rows = db.query(OrangeAdminConfig).order_by(OrangeAdminConfig.id).all()
    return [
        {"id": r.id, "vless_id": r.vless_id, "server_name": r.server_name, "host": r.host, "path": r.path,
         "expires_at": r.expires_at, "active": r.expires_at is not None and _aware(r.expires_at) > now,
         "use_count": r.use_count}
        for r in rows
    ]

@router.post("/orange")
async def add_orange_config(req: OrangeConfigRequest, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    host = req.host.strip()
    if not host.lower().endswith(".run.app"):
        raise HTTPException(status_code=400, detail="Host doit se terminer par .run.app")
    cfg = OrangeAdminConfig(
        vless_id=req.vless_id.strip(),
        server_name=req.server_name.strip(),
        host=host,
        path=req.path.strip() or "/",
        expires_at=datetime.utcnow() + timedelta(minutes=max(1, req.expiry_minutes)),
        created_at=datetime.utcnow(),
        use_count=0,
    )
    db.add(cfg)
    db.commit()
    return {"id": cfg.id, "expires_at": cfg.expires_at, "message": "Config Orange ajoutée"}

@router.delete("/orange/{cfg_id}")
async def delete_orange_config(cfg_id: int, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    n = db.query(OrangeAdminConfig).filter(OrangeAdminConfig.id == cfg_id).delete()
    db.commit()
    return {"deleted": bool(n)}


# --- Payloads (/addpayload, /listpayload, /delpayload) ---
@router.get("/payloads")
async def list_payloads(admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    return db.query(DevPayload).all()

@router.post("/payloads")
async def add_payload(req: DevPayloadRequest, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    row = DevPayload(pays=req.pays, reseau=req.reseau, payload=req.payload, quantite_mo=req.quantite_mo)
    db.add(row)
    db.commit()
    return {"id": row.id, "message": "Payload enregistré"}

@router.delete("/payloads/{p_id}")
async def delete_payload(p_id: int, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    db.query(DevPayload).filter(DevPayload.id == p_id).delete()
    db.commit()
    return {"deleted": True}


# --- SNI (/addsni, /listsni, /delsni) ---
@router.get("/snis")
async def list_snis(admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    return db.query(DevSNI).all()

@router.post("/snis")
async def add_sni(req: DevSNIRequest, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    row = DevSNI(pays=req.pays, reseau=req.reseau, sni=req.sni)
    db.add(row)
    db.commit()
    return {"id": row.id, "message": "SNI enregistré"}

@router.delete("/snis/{s_id}")
async def delete_sni(s_id: int, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    db.query(DevSNI).filter(DevSNI.id == s_id).delete()
    db.commit()
    return {"deleted": True}


class RewardConfigUpdate(BaseModel):
    extra_spin_stars_cost: int | None = None
    max_extra_spins_per_week: int | None = None
    weights: dict | None = None
    product_costs: dict | None = None


@router.get("/reward-config")
async def get_reward_config(admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    from app.services.diamonds import load_reward_config
    return load_reward_config(db)


@router.put("/reward-config")
async def put_reward_config(req: RewardConfigUpdate, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    from app.services.diamonds import save_reward_config
    data = {k: v for k, v in req.model_dump().items() if v is not None}
    return save_reward_config(db, data)


class GrantStarsRequest(BaseModel):
    email: str
    amount: int
    note: str = "admin"


@router.post("/grant-stars")
async def grant_stars(req: GrantStarsRequest, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    if req.amount == 0:
        raise HTTPException(status_code=400, detail="amount ne peut pas être 0")
    target = db.query(AppUser).filter(AppUser.email == req.email.strip().lower()).first()
    if not target:
        raise HTTPException(status_code=404, detail="Utilisateur cible introuvable")
    from app.services.diamonds import credit_stars, star_balance
    bal = credit_stars(db, target, req.amount, "admin_grant", req.note or "admin")
    db.commit()
    return {"email": target.email, "delta": req.amount, "stars": bal, "message": f"{req.amount:+d} étoile(s) → solde {bal}"}
