"""Génération HA Tunnel (.hat) directement en mémoire.

Même logique que codecs/modifier-hat.py (AES-ECB + PKCS#7 + base64),
mais sans lancer de sous-processus : aucun print, aucun problème
d'encodage console sur Vercel, aucune copie des templates.
"""
from __future__ import annotations

import base64
import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from Crypto.Cipher import AES

HAT_KEY = b"8515D40BD04D8C97"
AES_KEY = hashlib.sha1(HAT_KEY).digest()[:16]


def _pad(data: bytes, bs: int = 16) -> bytes:
    p = bs - (len(data) % bs)
    return data + bytes([p]) * p


def _unpad(data: bytes, bs: int = 16) -> bytes:
    if not data or len(data) % bs != 0:
        raise ValueError("longueur invalide")
    p = data[-1]
    if not (1 <= p <= bs) or data[-p:] != bytes([p]) * p:
        raise ValueError("padding invalide")
    return data[:-p]


def encrypt_hat(cfg: dict) -> bytes:
    compact = json.dumps(cfg, separators=(",", ":"), ensure_ascii=False)
    ct = AES.new(AES_KEY, AES.MODE_ECB).encrypt(_pad(compact.encode("utf-8")))
    return base64.b64encode(ct) + b"\n"


def decrypt_hat(raw: bytes) -> dict:
    for cand in (raw, raw.strip()):
        try:
            ct = base64.b64decode(cand.decode("ascii"), validate=True)
            if len(ct) % 16 != 0:
                raise ValueError("non aligné")
            pt = _unpad(AES.new(AES_KEY, AES.MODE_ECB).decrypt(ct))
            return json.loads(pt.decode("utf-8"))
        except Exception:
            continue
    raise ValueError("déchiffrement impossible")


def expiry_ms_end_of_day(day: datetime) -> int:
    d = day.astimezone(timezone.utc).replace(hour=23, minute=59, second=59, microsecond=999000)
    return int(d.timestamp() * 1000)


def _eligible(cfg: dict) -> bool:
    pv5 = cfg.get("profilev5")
    if not isinstance(pv5, dict) or pv5.get("isv5") is not True:
        return False
    extras = cfg.get("protextras", {})
    return not (isinstance(extras, dict) and extras.get("password", False))


def build_hat(templates: Iterable[Path], message: str, expiry_ms: int) -> bytes:
    """Choisit un template éligible au hasard et renvoie le .hat modifié."""
    pool = list(templates)
    random.shuffle(pool)
    for path in pool:
        try:
            cfg = decrypt_hat(path.read_bytes())
        except Exception:
            continue
        if not _eligible(cfg):
            continue
        cfg["descriptionv5"] = message
        extras = cfg.setdefault("protextras", {})
        extras["expiry_value"] = expiry_ms
        extras["expiry"] = True
        data = encrypt_hat(cfg)
        if decrypt_hat(data) != cfg:
            raise RuntimeError("Vérification du fichier HA Tunnel échouée")
        return data
    raise RuntimeError("Aucun template HA Tunnel éligible")
