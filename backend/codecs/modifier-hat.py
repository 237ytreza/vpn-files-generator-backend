#!/usr/bin/env python3
"""
modifier.py — Choisit un .hat au hasard dans un dossier, applique
EXACTEMENT la même logique que modify_hat_final.py, puis écrit le
résultat dans le MÊME dossier.

Usage :
    python modifier.py 31/12/2026 "nouveau message"
    python modifier.py 31/12/2026 "nouveau message" -d C:\\chemin\\hats
    python modifier.py 31/12/2026 "nouveau message" -d ./mes_hats --seed 42

Règles :
    - Choisit un .hat au hasard dans le dossier (défaut : dossier courant)
    - Le déchiffre
    - Si protextras.password == true → ABANDON, on en choisit un autre
    - Si le JSON n'a pas profilev5.isv5 == true → ABANDON
    - Applique descriptionv5 = message et expiry_value = date
    - Rechiffre et écrit <stem>.hat dans le MÊME dossier (anti-doublon)
"""

import base64
import hashlib
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from Crypto.Cipher import AES

HAT_KEY = b"8515D40BD04D8C97"
AES_KEY = hashlib.sha1(HAT_KEY).digest()[:16]


# =====================================================================
# Crypto couche externe (AES-ECB + PKCS#7 + base64) — IDENTIQUE à modify_hat_final.py
# =====================================================================

def pkcs7_pad(data: bytes, bs: int = 16) -> bytes:
    p = bs - (len(data) % bs)
    return data + bytes([p]) * p


def pkcs7_unpad(data: bytes, bs: int = 16) -> bytes:
    if not data or len(data) % bs != 0:
        raise ValueError("longueur invalide")
    p = data[-1]
    if not (1 <= p <= bs) or data[-p:] != bytes([p]) * p:
        raise ValueError("padding invalide")
    return data[:-p]


def encrypt_outer(json_text: str) -> str:
    padded = pkcs7_pad(json_text.encode("utf-8"))
    ct = AES.new(AES_KEY, AES.MODE_ECB).encrypt(padded)
    return base64.b64encode(ct).decode("ascii")


def decrypt_outer(path: Path) -> dict:
    """Lit un .hat et retourne le JSON parsé."""
    raw = path.read_bytes()
    for cand in (raw, raw.rstrip(b"\r\n")):
        try:
            ct = base64.b64decode(cand.decode("ascii"), validate=True)
            if len(ct) % 16 != 0:
                raise ValueError("non aligné")
            pt = pkcs7_unpad(AES.new(AES_KEY, AES.MODE_ECB).decrypt(ct))
            return json.loads(pt.decode("utf-8"))
        except Exception:
            continue
    raise ValueError("déchiffrement impossible")


# =====================================================================
# Utilitaires — IDENTIQUES à modify_hat_final.py
# =====================================================================

def unique_path(path: Path) -> Path:
    """config.hat → config_1.hat → config_2.hat … jusqu'à un nom libre."""
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    i = 1
    while True:
        candidate = path.with_name(f"{stem}_{i}{suffix}")
        if not candidate.exists():
            return candidate
        i += 1


def parse_date(date_str: str) -> int:
    """
    'JJ/MM/AAAA' → timestamp ms UTC, fin de journée (23:59:59.999).
    """
    try:
        dt = datetime.strptime(date_str, "%d/%m/%Y").replace(tzinfo=timezone.utc)
    except ValueError:
        raise ValueError(
            f"Format de date invalide : {date_str!r} "
            f"(attendu JJ/MM/AAAA, ex: 31/12/2026)"
        )
    dt = dt.replace(hour=23, minute=59, second=59, microsecond=999000)
    return int(dt.timestamp() * 1000)


# =====================================================================
# Filtres d'éligibilité
# =====================================================================

def is_v5(cfg: dict) -> bool:
    pv5 = cfg.get("profilev5")
    if not isinstance(pv5, dict):
        return False
    return pv5.get("isv5") is True


def is_password_protected(cfg: dict) -> bool:
    protextras = cfg.get("protextras", {})
    if not isinstance(protextras, dict):
        return False
    return bool(protextras.get("password", False))


# =====================================================================
# Main
# =====================================================================

def main() -> int:
    # --- Arguments ---
    argv = sys.argv[1:]
    if len(argv) < 2:
        print(__doc__)
        return 2

    date_arg = argv[0]
    message_arg = argv[1]

    source_dir = None
    seed = None

    i = 2
    while i < len(argv):
        a = argv[i]
        if a in ("-d", "--dir"):
            if i + 1 >= len(argv):
                print(f"[!] {a} nécessite un chemin", file=sys.stderr)
                return 2
            source_dir = Path(argv[i + 1])
            i += 2
        elif a == "--seed":
            if i + 1 >= len(argv):
                print("--seed nécessite un entier", file=sys.stderr)
                return 2
            seed = int(argv[i + 1])
            i += 2
        else:
            print(f"[!] Argument inconnu : {a}", file=sys.stderr)
            return 2

    # --- Dossier de travail (source ET sortie) ---
    work_dir = (source_dir or Path.cwd()).resolve()
    if not work_dir.is_dir():
        print(f"[!] Dossier introuvable : {work_dir}", file=sys.stderr)
        return 2

    # --- Parsing de la date ---
    try:
        expiry_ms = parse_date(date_arg)
    except ValueError as e:
        print(f"[!] {e}", file=sys.stderr)
        return 1

    dt = datetime.fromtimestamp(expiry_ms / 1000, tz=timezone.utc)

    # --- Scan des .hat ---
    hats = sorted(p for p in work_dir.glob("*.hat") if p.is_file())
    if not hats:
        print(f"[!] Aucun .hat dans : {work_dir}", file=sys.stderr)
        return 2

    print(f"[i] Dossier          : {work_dir}")
    print(f"[i] {len(hats)} .hat trouvés")
    print(f"[i] Date d'expiration: {dt.strftime('%Y-%m-%d %H:%M:%S UTC')} "
          f"({expiry_ms} ms)")
    print(f"[i] Message          : {message_arg!r}")

    # --- Tirage aléatoire + parcours ---
    if seed is not None:
        random.seed(seed)
    random.shuffle(hats)

    input_path = None
    cfg = None
    skipped_pwd = 0
    skipped_v5 = 0
    skipped_err = 0

    print("\n[i] Sélection d'un fichier éligible…")
    for hat in hats:
        try:
            candidate_cfg = decrypt_outer(hat)
        except Exception:
            skipped_err += 1
            print(f"  [skip] {hat.name} : déchiffrement échoué")
            continue

        if not is_v5(candidate_cfg):
            skipped_v5 += 1
            print(f"  [skip] {hat.name} : pas un v5")
            continue

        if is_password_protected(candidate_cfg):
            skipped_pwd += 1
            print(f"  [skip] {hat.name} : password:true")
            continue

        input_path = hat
        cfg = candidate_cfg
        break

    if input_path is None:
        print(f"\n[!] Aucun fichier éligible.", file=sys.stderr)
        print(f"    {skipped_pwd} rejeté(s) pour password:true", file=sys.stderr)
        print(f"    {skipped_v5} rejeté(s) pour format non-v5", file=sys.stderr)
        print(f"    {skipped_err} rejeté(s) pour erreur", file=sys.stderr)
        return 3

    print(f"\n[+] Fichier retenu   : {input_path.name}")
    print(f"[+] Déchiffrement OK.")

    # --- Modifications : IDENTIQUES à modify_hat_final.py ---
    cfg["descriptionv5"] = message_arg
    protextras = cfg.setdefault("protextras", {})
    protextras["expiry_value"] = expiry_ms
    protextras["expiry"] = True
    print("[+] descriptionv5 et expiry_value modifiés.")

    # --- Sérialisation + rechiffrement : IDENTIQUES à modify_hat_final.py ---
    compact = json.dumps(cfg, separators=(",", ":"), ensure_ascii=False)
    b64 = encrypt_outer(compact)

    # --- Écriture dans le MÊME dossier (work_dir), renommage anti-doublon ---
    out_name = input_path.stem + ".hat"
    out_path = unique_path(work_dir / out_name)
    out_path.write_bytes(b64.encode("ascii") + b"\n")

    print(f"\n[+] Écrit : {out_path}")
    print(f"    plaintext : {len(compact)} octets")
    print(f"    .hat      : {len(b64)} caractères base64")

    # --- Vérification round-trip : IDENTIQUE à modify_hat_final.py ---
    try:
        back = decrypt_outer(out_path)
        if back == cfg:
            print("[✅] Round-trip OK.")
            return 0
        else:
            print("[❌] Round-trip incohérent.")
            return 3
    except Exception as e:
        print(f"[❌] Vérification impossible : {e}")
        return 3


if __name__ == "__main__":
    sys.exit(main())