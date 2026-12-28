"""Orange 2 — aligné bot (pool comptes + apps nm/dt/np)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.dependencies import get_verified_user, get_admin_user
from app.db.session import get_db
from app.db.models_api import AppUser, Orange2Account, Orange2Delivery, AppPremiumAccount, AppPremiumPlusAccount
from app.services import orange2_core as core
from app.core.config import settings

router = APIRouter(prefix="/api/v1/orange2", tags=["orange2"])


def _plan(db: Session, user: AppUser) -> str:
    if user.email.strip().lower() in settings.admin_emails_list:
        return "premiumplus"
    now = datetime.now(timezone.utc)
    if db.query(AppPremiumPlusAccount).filter(
        AppPremiumPlusAccount.app_user_id == user.id,
        AppPremiumPlusAccount.expires_at > now,
    ).first():
        return "premiumplus"
    if db.query(AppPremiumAccount).filter(
        AppPremiumAccount.app_user_id == user.id,
        AppPremiumAccount.expires_at > now,
    ).first():
        return "premium"
    return "free"


def _default_values() -> dict:
    return {
        "min_serve_minutes": 30,
        "premium_pool_pct": 40,
        "premium_quota": 3,
        "premium_hours": 24,
        "premiumplus_quota": "unlimited",
        "premiumplus_hours": 168,
        "quota_window_hours": 168,
        "darktunnel_enabled": "1",
        "label_prefix": "Srv-",
        "file_message": "",
    }


@router.get("/apps")
async def list_apps(user: AppUser = Depends(get_verified_user)):
    return [
        {"id": core.APP_NETMOD, "vpn_type": "netmod", "name": "NetMod", "extension": ".nm"},
        {"id": core.APP_DARKTUNNEL, "vpn_type": "darktunnel", "name": "Dark Tunnel", "extension": ".dark"},
        {"id": core.APP_NPVT, "vpn_type": "npvt", "name": "NPV Tunnel", "extension": ".npvt"},
    ]


@router.get("/servers")
async def list_servers(user: AppUser = Depends(get_verified_user), db: Session = Depends(get_db)):
    plan = _plan(db, user)
    now = datetime.now(timezone.utc)
    values = _default_values()
    rows = (
        db.query(Orange2Account)
        .filter(Orange2Account.is_active == True)  # noqa: E712
        .order_by(Orange2Account.expires_at.desc())
        .limit(100)
        .all()
    )
    views = []
    for r in rows:
        exp = r.expires_at
        if exp is not None and getattr(exp, "tzinfo", None) is None:
            exp = exp.replace(tzinfo=timezone.utc)
        views.append(core.AccountView(id=r.id, domain=r.domain, expires_at=exp, verified=bool(r.verified_at)))
    visible = core.visible_accounts(plan, views, now, values)
    return {
        "plan": plan,
        "servers": [
            {
                "id": a.id,
                "label": core.server_label(values["label_prefix"], a, plan, now, values),
                "domain": a.domain,
                "expires_at": a.expires_at.isoformat(),
                "remaining": core.format_duration(a.expires_at - now),
            }
            for a in visible
        ],
    }


class Orange2GenerateRequest(BaseModel):
    app: str
    account_id: int


@router.post("/generate")
async def generate_orange2(
    req: Orange2GenerateRequest,
    user: AppUser = Depends(get_verified_user),
    db: Session = Depends(get_db),
):
    plan = _plan(db, user)
    now = datetime.now(timezone.utc)
    values = _default_values()
    app = req.app.strip().lower()
    if app not in core.APPS:
        raise HTTPException(status_code=400, detail="app doit être nm, dt ou np")

    rows = db.query(Orange2Account).filter(Orange2Account.is_active == True).all()  # noqa: E712
    views = []
    for r in rows:
        exp = r.expires_at
        if exp is not None and getattr(exp, "tzinfo", None) is None:
            exp = exp.replace(tzinfo=timezone.utc)
        views.append(core.AccountView(id=r.id, domain=r.domain, expires_at=exp, verified=bool(r.verified_at)))

    decision = core.decide(
        plan=plan,
        app=app,
        account_id=req.account_id,
        accounts=views,
        counted_events=[],
        has_inflight=False,
        duplicate=False,
        now=now,
        values=values,
    )
    if decision.kind != "ok":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Orange2: {decision.kind}")

    account = db.query(Orange2Account).filter(Orange2Account.id == req.account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Compte introuvable")

    request_key = f"web-{user.id}-{uuid.uuid4().hex[:16]}"
    db.add(
        Orange2Delivery(
            app_user_id=user.id,
            telegram_id=None,
            account_id=account.id,
            vpn_type=core.APP_TO_VPN[app],
            plan=plan,
            status=core.CONFIRMED,
            request_key=request_key,
        )
    )
    db.commit()

    fields = core.generation_fields(
        domain=account.domain,
        username=account.username,
        password="[server-side]",
        file_expiry=decision.file_expiry or now,
        message=values.get("file_message") or "",
        ssh_host=account.ssh_host or "18.64.211.67",
        ssh_port=account.ssh_port or "80",
    )
    return {
        "request_key": request_key,
        "vpn_type": core.APP_TO_VPN[app],
        "account_id": account.id,
        "filename": core.PUBLIC_FILENAMES.get(app, "ORANGE2.bin"),
        "fields": fields,
        "file_expiry": (decision.file_expiry or now).isoformat(),
    }


class Orange2AccountIn(BaseModel):
    domain: str
    username: str
    password_encrypted: str
    expires_at: datetime
    ssh_host: str = "18.64.211.67"
    ssh_port: str = "80"


@router.post("/admin/accounts")
async def admin_add_account(body: Orange2AccountIn, admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    row = Orange2Account(
        domain=body.domain.strip(),
        username=body.username.strip(),
        password_encrypted=body.password_encrypted,
        expires_at=body.expires_at,
        ssh_host=body.ssh_host,
        ssh_port=body.ssh_port,
        is_active=True,
        source="admin_api",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "domain": row.domain, "expires_at": row.expires_at}


@router.get("/admin/accounts")
async def admin_list_accounts(admin: AppUser = Depends(get_admin_user), db: Session = Depends(get_db)):
    rows = db.query(Orange2Account).order_by(Orange2Account.id.desc()).limit(200).all()
    return [
        {"id": r.id, "domain": r.domain, "username": r.username, "expires_at": r.expires_at, "is_active": r.is_active, "source": r.source}
        for r in rows
    ]
