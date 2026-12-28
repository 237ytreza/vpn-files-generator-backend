"""Diamants, étoiles, roue (tour gratuit + tours bonus en étoiles), barèmes réglables."""
from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models_api import AppUser, AppWheelSpin, AppDiamondLedger, BotSetting
from app.services.generator_engine import get_int_setting, get_setting_value

# --- Défauts (jugés addictifs mais pas trop généreux) ---
DEFAULT_EXTRA_SPIN_STARS = 8  # coût d'un tour bonus
DEFAULT_MAX_EXTRA_SPINS = 3  # max tours payants / semaine
# Poids sur 1000 : chaque paliers diamant < 50 (5 %)
DEFAULT_WEIGHTS = {
    "d1": 40,
    "d2": 30,
    "d3": 20,
    "d4": 15,
    "d5": 10,
    "s1": 120,  # 1 étoile — fréquent, entretient la boucle
    "s2": 60,  # 2 étoiles
    "s3": 25,  # 3 étoiles
    # empty = reste
}
DEFAULT_PRODUCT_COSTS = {
    "hat_no_expiry": 15,
    "orange_7": 5,
    "orange_15": 9,
    "orange_30": 15,
}

PRODUCT_META = {
    "hat_no_expiry": {
        "label": "HA Tunnel longue durée",
        "vpn_type": "hat",
        "force_days": 3650,
        "description": "Fichier HA Tunnel à expiration très lointaine (≈ 10 ans côté fichier).",
    },
    "orange_7": {
        "label": "Orange Illimité 7 jours",
        "vpn_type": "orange",
        "force_days": 7,
        "description": "Profil Orange Illimité — 7 jours.",
    },
    "orange_15": {
        "label": "Orange Illimité 15 jours",
        "vpn_type": "orange",
        "force_days": 15,
        "description": "Profil Orange Illimité — 15 jours.",
    },
    "orange_30": {
        "label": "Orange Illimité 30 jours",
        "vpn_type": "orange",
        "force_days": 30,
        "description": "Profil Orange Illimité — 30 jours.",
    },
}


def iso_week_key(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    year, week, _ = now.isocalendar()
    return f"{year}-W{week:02d}"


def diamond_balance(user: AppUser) -> int:
    return int(getattr(user, "diamonds", 0) or 0)


def star_balance(user: AppUser) -> int:
    return int(getattr(user, "stars", 0) or 0)


def _set_setting(db: Session, key: str, value: str) -> None:
    row = db.query(BotSetting).filter(BotSetting.key == key).first()
    if not row:
        db.add(BotSetting(key=key, value=str(value)))
    else:
        row.value = str(value)


def load_reward_config(db: Session) -> dict[str, Any]:
    """Barème complet (défauts + overrides admin via bot_settings)."""
    weights = {k: get_int_setting(db, f"wheel_weight_{k}", v) for k, v in DEFAULT_WEIGHTS.items()}
    # Cap chaque poids diamant pour rester < 5 % si total ≈ 1000
    for k in ("d1", "d2", "d3", "d4", "d5"):
        weights[k] = max(0, min(49, int(weights[k])))
    for k in ("s1", "s2", "s3"):
        weights[k] = max(0, min(400, int(weights[k])))
    product_costs = {
        pid: max(1, get_int_setting(db, f"diamond_cost_{pid}", DEFAULT_PRODUCT_COSTS[pid]))
        for pid in DEFAULT_PRODUCT_COSTS
    }
    return {
        "extra_spin_stars_cost": max(1, get_int_setting(db, "wheel_extra_spin_stars", DEFAULT_EXTRA_SPIN_STARS)),
        "max_extra_spins_per_week": max(0, min(20, get_int_setting(db, "wheel_max_extra_spins", DEFAULT_MAX_EXTRA_SPINS))),
        "weights": weights,
        "product_costs": product_costs,
    }


def save_reward_config(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    if "extra_spin_stars_cost" in data:
        _set_setting(db, "wheel_extra_spin_stars", str(int(data["extra_spin_stars_cost"])))
    if "max_extra_spins_per_week" in data:
        _set_setting(db, "wheel_max_extra_spins", str(int(data["max_extra_spins_per_week"])))
    weights = data.get("weights") or {}
    for k in DEFAULT_WEIGHTS:
        if k in weights:
            _set_setting(db, f"wheel_weight_{k}", str(int(weights[k])))
    costs = data.get("product_costs") or {}
    for pid in DEFAULT_PRODUCT_COSTS:
        if pid in costs:
            _set_setting(db, f"diamond_cost_{pid}", str(int(costs[pid])))
    db.commit()
    return load_reward_config(db)


def build_wheel_table(weights: dict[str, int]) -> list[tuple[int, int]]:
    """Liste de (diamonds, stars) selon les poids ; total complété à ≥ 1000 avec (0,0)."""
    table: list[tuple[int, int]] = []
    table += [(1, 0)] * max(0, weights.get("d1", 0))
    table += [(2, 0)] * max(0, weights.get("d2", 0))
    table += [(3, 0)] * max(0, weights.get("d3", 0))
    table += [(4, 0)] * max(0, weights.get("d4", 0))
    table += [(5, 0)] * max(0, weights.get("d5", 0))
    table += [(0, 1)] * max(0, weights.get("s1", 0))
    table += [(0, 2)] * max(0, weights.get("s2", 0))
    table += [(0, 3)] * max(0, weights.get("s3", 0))
    filled = len(table)
    empty = max(1000 - filled, 50)  # toujours une masse de « rien »
    table += [(0, 0)] * empty
    return table


def list_products(db: Session | None = None) -> list[dict]:
    costs = DEFAULT_PRODUCT_COSTS
    if db is not None:
        costs = load_reward_config(db)["product_costs"]
    out = []
    for pid, meta in PRODUCT_META.items():
        out.append(
            {
                "id": pid,
                "label": meta["label"],
                "cost": costs[pid],
                "description": meta["description"],
            }
        )
    return out


def credit_diamonds(db: Session, user: AppUser, amount: int, reason: str, note: str = "") -> int:
    amount = int(amount)
    if amount == 0:
        return diamond_balance(user)
    user.diamonds = max(0, diamond_balance(user) + amount)
    db.add(
        AppDiamondLedger(
            app_user_id=user.id,
            delta=amount,
            reason=reason[:64],
            note=(note or "")[:255],
        )
    )
    return user.diamonds


def spend_diamonds(db: Session, user: AppUser, amount: int, reason: str, note: str = "") -> int:
    amount = abs(int(amount))
    if diamond_balance(user) < amount:
        raise ValueError("Diamants insuffisants")
    return credit_diamonds(db, user, -amount, reason, note)


def credit_stars(db: Session, user: AppUser, amount: int, reason: str, note: str = "") -> int:
    amount = int(amount)
    if amount == 0:
        return star_balance(user)
    user.stars = max(0, star_balance(user) + amount)
    db.add(
        AppDiamondLedger(
            app_user_id=user.id,
            delta=amount,
            reason=f"stars:{reason}"[:64],
            note=(note or "")[:255],
        )
    )
    return user.stars


def spend_stars(db: Session, user: AppUser, amount: int, reason: str, note: str = "") -> int:
    amount = abs(int(amount))
    if star_balance(user) < amount:
        raise ValueError("Étoiles insuffisantes")
    return credit_stars(db, user, -amount, reason, note)


# Compat anciens imports
def balance(user: AppUser) -> int:
    return diamond_balance(user)


def credit(db: Session, user: AppUser, amount: int, reason: str, note: str = "") -> int:
    return credit_diamonds(db, user, amount, reason, note)


def spend(db: Session, user: AppUser, amount: int, reason: str, note: str = "") -> int:
    return spend_diamonds(db, user, amount, reason, note)


def wheel_status(db: Session, user: AppUser) -> dict[str, Any]:
    cfg = load_reward_config(db)
    week = iso_week_key()
    row = (
        db.query(AppWheelSpin)
        .filter(AppWheelSpin.app_user_id == user.id, AppWheelSpin.iso_week == week)
        .first()
    )
    free_available = row is None
    extra_used = int(getattr(row, "extra_count", 0) or 0) if row else 0
    max_extra = cfg["max_extra_spins_per_week"]
    extra_left = max(0, max_extra - extra_used)
    return {
        "iso_week": week,
        "free_available": free_available,
        "extra_left": extra_left,
        "extra_spin_stars_cost": cfg["extra_spin_stars_cost"],
        "max_extra_spins_per_week": max_extra,
        "diamonds": diamond_balance(user),
        "stars": star_balance(user),
        "can_extra": (not free_available) and extra_left > 0 and star_balance(user) >= cfg["extra_spin_stars_cost"],
        "weights": cfg["weights"],
        "product_costs": cfg["product_costs"],
    }


def spin_wheel(db: Session, user: AppUser, use_extra: bool = False) -> dict[str, Any]:
    cfg = load_reward_config(db)
    week = iso_week_key()
    row = (
        db.query(AppWheelSpin)
        .filter(AppWheelSpin.app_user_id == user.id, AppWheelSpin.iso_week == week)
        .first()
    )
    paid_stars = 0

    if row is None:
        if use_extra:
            # Pas encore de tour gratuit : on force le gratuit d'abord
            use_extra = False
        row = AppWheelSpin(
            app_user_id=user.id,
            iso_week=week,
            diamonds_won=0,
            stars_won=0,
            extra_count=0,
        )
        db.add(row)
        is_extra = False
    else:
        if not use_extra:
            st = wheel_status(db, user)
            return {
                "diamonds_won": int(row.diamonds_won or 0),
                "stars_won": int(getattr(row, "stars_won", 0) or 0),
                "diamonds": diamond_balance(user),
                "stars": star_balance(user),
                "already_used": True,
                "used_extra": False,
                "extra_spin_stars_cost": cfg["extra_spin_stars_cost"],
                "can_extra": st["can_extra"],
                "extra_left": st["extra_left"],
                "message": "Tour gratuit déjà utilisé. Utilisez des étoiles pour un tour bonus.",
            }
        extra_used = int(getattr(row, "extra_count", 0) or 0)
        if extra_used >= cfg["max_extra_spins_per_week"]:
            return {
                "diamonds_won": 0,
                "stars_won": 0,
                "diamonds": diamond_balance(user),
                "stars": star_balance(user),
                "already_used": True,
                "used_extra": True,
                "extra_spin_stars_cost": cfg["extra_spin_stars_cost"],
                "can_extra": False,
                "extra_left": 0,
                "message": "Maximum de tours bonus atteint cette semaine.",
            }
        cost = cfg["extra_spin_stars_cost"]
        try:
            spend_stars(db, user, cost, "wheel_extra", week)
        except ValueError:
            return {
                "diamonds_won": 0,
                "stars_won": 0,
                "diamonds": diamond_balance(user),
                "stars": star_balance(user),
                "already_used": True,
                "used_extra": False,
                "extra_spin_stars_cost": cost,
                "can_extra": False,
                "extra_left": cfg["max_extra_spins_per_week"] - extra_used,
                "message": f"Il faut {cost} étoiles pour un tour bonus.",
            }
        paid_stars = cost
        row.extra_count = extra_used + 1
        is_extra = True

    table = build_wheel_table(cfg["weights"])
    d_won, s_won = random.choice(table)
    row.diamonds_won = d_won
    row.stars_won = s_won
    if d_won:
        credit_diamonds(db, user, d_won, "wheel", f"roue {week}")
    if s_won:
        credit_stars(db, user, s_won, "wheel", f"roue {week}")
    db.commit()

    parts = []
    if d_won:
        parts.append(f"+{d_won} diamant(s)")
    if s_won:
        parts.append(f"+{s_won} étoile(s)")
    if not parts:
        parts.append("Rien cette fois")
    if is_extra:
        parts.append(f"(tour bonus, −{paid_stars} ★)")

    st = wheel_status(db, user)
    return {
        "diamonds_won": d_won,
        "stars_won": s_won,
        "diamonds": diamond_balance(user),
        "stars": star_balance(user),
        "already_used": False,
        "used_extra": is_extra,
        "extra_spin_stars_cost": cfg["extra_spin_stars_cost"],
        "can_extra": st["can_extra"],
        "extra_left": st["extra_left"],
        "message": " · ".join(parts),
    }


def resolve_product(product_id: str | None, db: Session | None = None) -> dict | None:
    if not product_id or product_id not in PRODUCT_META:
        return None
    meta = PRODUCT_META[product_id]
    cost = DEFAULT_PRODUCT_COSTS[product_id]
    if db is not None:
        cost = load_reward_config(db)["product_costs"][product_id]
    return {
        "id": product_id,
        "label": meta["label"],
        "cost": cost,
        "vpn_type": meta["vpn_type"],
        "force_days": meta["force_days"],
        "description": meta["description"],
    }
