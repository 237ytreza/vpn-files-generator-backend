from __future__ import annotations
import os
import json
import shutil
import hashlib
import subprocess
import sys
import tempfile

_UTF8_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.models_api import (
    AppUser, BotSetting, OrangeAdminConfig, OrangeFile,
    SSHAccount, ZIVPNUDPAccount, DevPayload, DevSNI
)

BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
CODECS_DIR = BACKEND_ROOT / "codecs"
TEMPLATES_DIR = BACKEND_ROOT / "templates"
FALLBACK_OUTPUT_DIR = Path(tempfile.gettempdir()) / "output"


def _ensure_output_dir() -> Path:
    """Crée le dossier de sortie ; si le disque est en lecture seule (Vercel),
    se replie automatiquement sur /tmp/output, seul emplacement inscriptible."""
    for candidate in (Path(settings.OUTPUT_DIR), FALLBACK_OUTPUT_DIR):
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_test"
            probe.write_bytes(b"")
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue
    raise RuntimeError(f"Aucun dossier de sortie inscriptible ({settings.OUTPUT_DIR}, {FALLBACK_OUTPUT_DIR})")


OUTPUT_DIR = _ensure_output_dir()

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def get_setting_value(db: Session, key: str, default: str = "") -> str:
    row = db.query(BotSetting).filter(BotSetting.key == key).first()
    return row.value if row else default


class OrangeUnavailable(Exception):
    pass


ORANGE_PUBLIC_NAME = "ORANGE_ILLIMITE_RAPIDE.dark"
ORANGE_MAX_AGE = timedelta(hours=4, minutes=30)
ORANGE_EMPTY_MSG = ("DESOLE AUCUN FICHIER ORANGE ILLIMITE RAPIDE DISPONIBLE "
                    "POUR L INSTANT PATIENTER QUELQUES MINUTES AVANT RENOUVELLEMENT")


def get_int_setting(db: Session, key: str, default: int) -> int:
    try:
        return int(get_setting_value(db, key, str(default)) or default)
    except ValueError:
        return default


def _as_utc(dt):
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _orange_host_ok(content: str) -> bool:
    """Copie de orange_host_ok du bot : refuse les VLESS dont Host ne finit pas par .run.app."""
    import base64
    text = (content or "").strip()
    if not text:
        return False
    if "://" not in text:
        return True
    try:
        body = "".join(text.split("://", 1)[1].split())
        data = json.loads(base64.b64decode(body + "=" * (-len(body) % 4)).decode("utf-8", errors="replace"))
    except Exception:
        return True
    if not isinstance(data, dict) or "encryptedLockedConfig" in data:
        return True
    hosts = []
    def walk(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if str(k).lower() in {"host", "serverhost"}:
                    if isinstance(v, str) and v.strip():
                        hosts.append(v.strip())
                    elif isinstance(v, dict) and "__bytes_utf8__" in v:
                        hosts.append(str(v["__bytes_utf8__"]).strip())
                walk(v)
        elif isinstance(obj, list):
            for it in obj:
                walk(it)
    walk(data)
    return bool(hosts) and all(h.lower().endswith(".run.app") for h in hosts)


def _replace_json_string_field(blob: str, key: str, new_value_escaped: str) -> str:
    """Remplace "key":"…" (1re occurrence) en gardant exactement le format du template."""
    import re
    pattern = re.compile(rf'("{re.escape(key)}"\s*:\s*")(?:\\.|[^"\\])*(")')
    new_blob, n = pattern.subn(lambda m: m.group(1) + new_value_escaped + m.group(2), blob, count=1)
    if n != 1:
        raise ValueError(f'Champ "{key}" introuvable dans EncryptedConfig')
    return new_blob


def _esc(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")


def _orange_from_template(cfg) -> bytes:
    """Même traitement que orange_template.generate_orange_dark du bot."""
    tpl = TEMPLATES_DIR / "darktunnel" / "template-orange_dechiffre.json"
    doc = json.loads(tpl.read_text(encoding="utf-8"))
    wrap = doc["_data"]["encryptedLockedConfig"]["EncryptedLockedConfig"]["V2RayConfig"]["EncryptedConfig"]
    blob = wrap["__bytes_utf8__"]
    path = cfg.path if cfg.path.startswith("/") else f"/{cfg.path}"
    blob = _replace_json_string_field(blob, "id", _esc(cfg.vless_id))
    blob = _replace_json_string_field(blob, "serverName", _esc(cfg.server_name))
    blob = _replace_json_string_field(blob, "Host", _esc(cfg.host))
    blob = _replace_json_string_field(blob, "path", path.replace("/", "\\/"))
    wrap["__bytes_utf8__"] = blob
    doc["_data"]["encryptedLockedConfig"]["LockedAppConfig"]["ExpiredAtTimestamp"] = int(_as_utc(cfg.expires_at).timestamp() * 1000)
    meta = doc.get("_meta") or {}
    meta.update(outer_url_safe=False, outer_strip_pad=False, outer_int64_positions=[], inner_int64_positions=[])
    doc["_meta"] = meta
    with tempfile.TemporaryDirectory() as tmpdir:
        dec = Path(tmpdir) / "modifie.json"
        out = Path(tmpdir) / "out.dark"
        dec.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        subprocess.run([sys.executable, str(CODECS_DIR / "chiffrer-darktunnel-final.py"), str(dec), str(out)],
                       check=True, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=_UTF8_ENV)
        if not out.is_file() or out.stat().st_size < 16:
            raise RuntimeError("fichier .dark vide après chiffrement")
        return out.read_bytes()


def file_days(db: Session, is_premium: bool, force_days: int | None = None) -> int:
    """Durée de validité des configs (réglages bot days_free / days_premium)."""
    if force_days is not None:
        return max(1, int(force_days))
    key, default = ("days_premium", "4") if is_premium else ("days_free", "2")
    try:
        return max(1, int(get_setting_value(db, key, default) or default))
    except ValueError:
        return int(default)


def expire_file_ms(days: int) -> int:
    """Minuit UTC dans `days` jours, en millisecondes (identique au bot)."""
    target = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=max(1, int(days)))
    return int(target.timestamp() * 1000)


def socksip_mode(country: str, network: str) -> str:
    """udp pour Camtel / Moov CI / Vodafone|Vodacom RDC ; sinon ssh (identique au bot)."""
    c = (country or "").strip().lower()
    n = (network or "").strip().lower()
    if n == "camtel":
        return "udp"
    if "ivoire" in c and n == "moov":
        return "udp"
    if c in {"rdc", "congo"} and n in {"vodafone", "vodacom"}:
        return "udp"
    return "ssh"


def zivpn_mode(network: str) -> str:
    """UDP : Camtel, Moov, Vodafone/Vodacom ; SSH sinon (identique au bot)."""
    return "udp" if (network or "").strip().lower() in {"camtel", "moov", "vodafone", "vodacom"} else "ssh"


def pick_ssh_account(db: Session, country: str):
    q = db.query(SSHAccount).filter(SSHAccount.is_active == True)  # noqa: E712
    acc = q.filter(SSHAccount.country.ilike(country)).order_by(SSHAccount.use_count.asc()).first()
    return acc or q.order_by(SSHAccount.use_count.asc()).first()


def decrypt_ssh_password(acc) -> str:
    """Les mots de passe SSH du bot sont chiffrés en Fernet avec SSH_DB_KEY."""
    if not acc or not acc.password_encrypted:
        return ""
    if not settings.SSH_DB_KEY:
        raise RuntimeError("SSH_DB_KEY manquante (même valeur que le bot)")
    from cryptography.fernet import Fernet
    return Fernet(settings.SSH_DB_KEY.encode()).decrypt(acc.password_encrypted.encode()).decode()


def pick_payload(db: Session, country: str, network: str) -> str:
    row = (db.query(DevPayload).filter(DevPayload.pays.ilike(f"%{country}%"), DevPayload.reseau.ilike(f"%{network}%")).first()
           or db.query(DevPayload).filter(DevPayload.reseau.ilike(f"%{network}%")).first())
    return row.payload if row else ""


def pick_sni(db: Session, country: str, network: str) -> str | None:
    row = (db.query(DevSNI).filter(DevSNI.pays.ilike(f"%{country}%"), DevSNI.reseau.ilike(f"%{network}%")).first()
           or db.query(DevSNI).filter(DevSNI.reseau.ilike(f"%{network}%")).first())
    return row.sni if row else None


def _result(final_name: str, final_path: Path) -> Dict[str, Any]:
    return {
        "filename": final_name,
        "file_path": str(final_path),
        "file_size": final_path.stat().st_size,
        "sha256": sha256_file(final_path),
        "expires_at": datetime.now(timezone.utc) + timedelta(days=settings.STORAGE_DAYS),
    }

class GeneratorEngine:
    @staticmethod
    def generate(
        db: Session,
        user: AppUser,
        vpn_type: str,
        country: str,
        network: str,
        is_premium: bool,
        is_premium_plus: bool,
        is_admin: bool = False,
        force_days: int | None = None,
    ) -> Dict[str, Any]:
        vpn_type = vpn_type.lower()
        if vpn_type == "orange":
            result = GeneratorEngine._generate_orange(db, user, is_admin)
            if force_days is not None:
                result = dict(result)
                result["expires_at"] = datetime.now(timezone.utc) + timedelta(days=max(1, int(force_days)))
            return result
        elif vpn_type == "socksip":
            return GeneratorEngine._generate_socksip(db, country, network, is_premium, force_days)
        elif vpn_type == "zivpn":
            return GeneratorEngine._generate_zivpn(db, country, network, is_premium, force_days)
        elif vpn_type == "hat":
            return GeneratorEngine._generate_hat(db, country, network, is_premium, force_days)
        elif vpn_type in ("netmod", "darktunnel"):
            return GeneratorEngine._generate_dark_or_netmod(db, vpn_type, country, network, is_premium, force_days)
        elif vpn_type in ("npvt", "ehi", "orange2"):
            raise ValueError(
                f"{vpn_type} : utilisez le bot Telegram ou l'API Orange2 (/api/v1/orange2) — "
                "codecs/templates côté bot (npv tunnel final / http injector final / orange2 final)."
            )
        else:
            raise ValueError(f"Type VPN non supporté : {vpn_type}")

    @staticmethod
    def _generate_socksip(db: Session, country: str, network: str, is_premium: bool, force_days: int | None = None) -> Dict[str, Any]:
        mode = socksip_mode(country, network)
        tpl_name = "template_udp.json" if mode == "udp" else "template_ssh.json"
        tpl_file = TEMPLATES_DIR / "socksip" / tpl_name
        if not tpl_file.is_file():
            raise FileNotFoundError(f"Template SocksIP introuvable : {tpl_file}")

        data = json.loads(tpl_file.read_text(encoding="utf-8"))
        cfg = data["config"]

        cfg["expireFile"] = expire_file_ms(file_days(db, is_premium, force_days))
        # RÈGLE : Mensaje n'est jamais modifié

        if mode == "ssh":
            cfg["Payload"] = pick_payload(db, country, network)
        else:
            cfg["TypeTunnel"] = "5"
            cfg["UDPRequestType"] = "1"
            cfg["remotePortUDP"] = "1"      # startPort
            cfg["endPort"] = "65535"        # endPort
            udp = db.query(ZIVPNUDPAccount).filter(ZIVPNUDPAccount.is_active == True).first()
            if udp:
                cfg["CustomServerUDP"] = udp.host
                cfg["CustomUSernameUDP"] = udp.username
                cfg["CustomPasswordUDP"] = udp.password

        with tempfile.TemporaryDirectory() as tmpdir:
            json_tmp = Path(tmpdir) / "socksip_mod.json"
            json_tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            out_file = Path(tmpdir) / "out.sip"

            script = CODECS_DIR / "json2sip.py"
            subprocess.run([sys.executable, str(script), str(json_tmp), str(out_file), "--rebuild"], check=True, env=_UTF8_ENV)

            final_name = f"SOCKSIP_{country.upper()}_{network.upper()}_{int(datetime.now().timestamp())}.sip"
            final_path = OUTPUT_DIR / final_name
            shutil.copy2(out_file, final_path)

        return {
            "filename": final_name,
            "file_path": str(final_path),
            "file_size": final_path.stat().st_size,
            "sha256": sha256_file(final_path),
            "expires_at": datetime.now(timezone.utc) + timedelta(days=settings.STORAGE_DAYS)
        }

    @staticmethod
    def _generate_zivpn(db: Session, country: str, network: str, is_premium: bool, force_days: int | None = None) -> Dict[str, Any]:
        """Même appel que le bot : import de generate_ziv.py (boîte noire) puis generate_ziv()."""
        import importlib.util
        tpl_file = TEMPLATES_DIR / "zivpn" / "template.json"
        script = CODECS_DIR / "generate_ziv.py"
        mode = zivpn_mode(network)
        # RÈGLE : message de config = /filemess uniquement, jamais le message de contacts
        message = get_setting_value(db, "file_message", "") or None
        days = file_days(db, is_premium, force_days)
        extra: Dict[str, str] = {"beta": str(expire_file_ms(days))}

        spec = importlib.util.spec_from_file_location("generate_ziv_mod", script)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        final_name = f"ZIVPN_{country.upper()}_{network.upper()}_{int(datetime.now().timestamp())}.ziv"
        final_path = OUTPUT_DIR / final_name

        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "out.ziv"
            json_out = Path(tmpdir) / "out.json"
            if mode == "ssh":
                ssh = pick_ssh_account(db, country)
                host = (ssh.host if ssh else "") or ""
                port_s = str((ssh.ssh_ssl_port or ssh.ssh_port) if ssh else "443") or "443"
                port = int(port_s) if port_s.isdigit() else 443
                user = (ssh.username if ssh else "") or ""
                password = decrypt_ssh_password(ssh) if ssh else ""
                sni = pick_sni(db, country, network)
                payload = pick_payload(db, country, network)
                if payload:
                    extra["proxyPayload"] = payload
                if sni:
                    extra["sniHost"] = sni
                mod.generate_ziv(
                    json_file=tpl_file, protocol="ssh", host=host or "0.0.0.0", port=port,
                    ssh_allinone=f"{user}:{password}@{host}:{port}" if user and password and host else None,
                    proxy=f"{host}:{port}" if host else None, sni=sni, message=message,
                    output=out_file, save_json=True, json_output=json_out, extra_entries=extra,
                )
            else:
                udp = db.query(ZIVPNUDPAccount).filter(ZIVPNUDPAccount.is_active == True).first()  # noqa: E712
                host = (udp.host if udp else "") or ""
                user = (udp.username if udp else "") or ""
                password = (udp.password if udp else "") or ""
                if host:
                    extra["sshServer"] = host
                    extra["udpserver"] = host
                if user and password and host:
                    extra["sshAllinOne"] = f"{user}:{password}@{host}:1-65535"
                mod.generate_ziv(
                    json_file=tpl_file, protocol="udp", host=host or "0.0.0.0", port=None,
                    udp_auth=password or None, message=message,
                    output=out_file, save_json=True, json_output=json_out, extra_entries=extra,
                )
            if not out_file.is_file() or out_file.stat().st_size < 16:
                raise RuntimeError("Fichier .ziv non produit")
            shutil.copy2(out_file, final_path)

        return _result(final_name, final_path)

    @staticmethod
    def _generate_orange(db: Session, user: AppUser, is_admin: bool) -> Dict[str, Any]:
        """1) Config admin /addorange non expirée (prioritaire) -> template + chiffrement boîte noire.
        2) Sinon fichier Orange du bot (orange_files) non expiré, servi tel quel.
        Nom générique pour les non-admins ; la source n'est jamais exposée."""
        now = datetime.now(timezone.utc)
        stamp = int(now.timestamp())
        admin_cfg = (db.query(OrangeAdminConfig)
                       .filter(OrangeAdminConfig.expires_at > now.replace(tzinfo=None))
                       .order_by(OrangeAdminConfig.created_at.desc()).first())
        if admin_cfg:
            data = _orange_from_template(admin_cfg)
            admin_cfg.use_count = (admin_cfg.use_count or 0) + 1
            name = f"orange_admin_{admin_cfg.id}.dark" if is_admin else ORANGE_PUBLIC_NAME
        else:
            row = None
            rows = (db.query(OrangeFile).filter(OrangeFile.file_type == "orange")
                      .order_by(OrangeFile.expire_at.desc(), OrangeFile.created_at.desc()).limit(200).all())
            for r in rows:
                exp = _as_utc(r.expire_at) if r.expire_at else (_as_utc(r.created_at) + ORANGE_MAX_AGE if r.created_at else None)
                if exp is not None and exp <= now:
                    continue
                if _orange_host_ok(r.content or ""):
                    row = r
                    break
            if row is None:
                raise OrangeUnavailable(ORANGE_EMPTY_MSG)
            data = (row.content or "").encode("utf-8")
            name = (row.filename or f"orange_{row.post_id}.dark") if is_admin else ORANGE_PUBLIC_NAME

        final_path = OUTPUT_DIR / f"{user.id}_{stamp}_{name}"
        final_path.write_bytes(data)
        res = _result(name, final_path)
        return res

    @staticmethod
    def _generate_hat(db: Session, country: str, network: str, is_premium: bool, force_days: int | None = None) -> Dict[str, Any]:
        """Génère le .hat en mémoire (même logique que modifier-hat.py, sans sous-processus)."""
        from app.services.hat_codec import build_hat, expiry_ms_end_of_day
        src = sorted(p for p in (TEMPLATES_DIR / "hat").glob("*.hat") if p.is_file())
        if not src:
            raise FileNotFoundError("Aucun template HA Tunnel disponible")
        days = file_days(db, is_premium, force_days)
        expiry_ms = expiry_ms_end_of_day(datetime.now(timezone.utc) + timedelta(days=days))
        message = (get_setting_value(db, "file_message", "") or "HA Tunnel").strip() or "HA Tunnel"
        final_name = f"HAT_{country.upper()}_{network.upper()}_{int(datetime.now().timestamp())}.hat"
        final_path = OUTPUT_DIR / final_name
        final_path.write_bytes(build_hat(src, message, expiry_ms))
        return _result(final_name, final_path)

    @staticmethod
    def _generate_dark_or_netmod(db: Session, vpn_type: str, country: str, network: str, is_premium: bool, force_days: int | None = None) -> Dict[str, Any]:
        ext = ".dark" if vpn_type == "darktunnel" else ".nm"
        codec_name = "chiffrer-darktunnel-final.py" if vpn_type == "darktunnel" else "chiffrer-netmod.py"
        tpl_name = "template-darktunnel.json" if vpn_type == "darktunnel" else "template-netmod.json"

        script = CODECS_DIR / codec_name
        tpl_file = TEMPLATES_DIR / vpn_type / tpl_name

        final_name = f"{vpn_type.upper()}_{country.upper()}_{network.upper()}_{int(datetime.now().timestamp())}{ext}"
        final_path = OUTPUT_DIR / final_name

        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / f"out{ext}"
            subprocess.run([sys.executable, str(script), str(tpl_file), str(out_file)], check=True, env=_UTF8_ENV)
            shutil.copy2(out_file, final_path)

        return {
            "filename": final_name,
            "file_path": str(final_path),
            "file_size": final_path.stat().st_size,
            "sha256": sha256_file(final_path),
            "expires_at": datetime.now(timezone.utc) + timedelta(days=settings.STORAGE_DAYS)
        }
