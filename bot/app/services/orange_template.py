"""
Génération Orange depuis template-orange_dechiffre.json + paramètres admin.

Le JSON V2Ray interne contient des placeholders non JSON-strict
($SOCKS5_LISTEN_PORT, $MUX_ENABLED, …). On n'utilise donc PAS json.loads
sur ce blob : uniquement des remplacements ciblés qui préservent le reste.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = PROJECT_ROOT / "dark tunnel final" / "template-orange_dechiffre.json"
ENCRYPT = PROJECT_ROOT / "codecs" / "chiffrer-darktunnel-final.py"
if not ENCRYPT.is_file():
    ENCRYPT = PROJECT_ROOT / "dark tunnel final" / "chiffrer-darktunnel-final.py"


def _read_enc_blob(doc: dict) -> tuple[dict, str]:
    """Retourne (wrapper EncryptedConfig dict, chaîne interne)."""
    data = doc["_data"]
    wrap = data["encryptedLockedConfig"]["EncryptedLockedConfig"]["V2RayConfig"][
        "EncryptedConfig"
    ]
    if isinstance(wrap, dict) and "__bytes_utf8__" in wrap:
        return wrap, wrap["__bytes_utf8__"]
    raise ValueError("EncryptedConfig.__bytes_utf8__ manquant dans le template")


def load_template_defaults() -> dict[str, str]:
    doc = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    _, blob = _read_enc_blob(doc)
    defaults = {
        "id": _extract_str(blob, "id") or "",
        "serverName": _extract_str(blob, "serverName") or "",
        "Host": _extract_str(blob, "Host") or "",
        "path": _extract_path(blob) or "",
    }
    return defaults


def _extract_str(blob: str, key: str) -> str | None:
    # "key":"value"  (value sans guillemet interne non échappé simple)
    m = re.search(rf'"{re.escape(key)}"\s*:\s*"((?:\\.|[^"\\])*)"', blob)
    if not m:
        return None
    return bytes(m.group(1), "utf-8").decode("unicode_escape") if "\\" in m.group(1) else m.group(1)


def _extract_path(blob: str) -> str | None:
    raw = _extract_str(blob, "path")
    if raw is None:
        return None
    # \/Telegram\/… → /Telegram/…
    return raw.replace("\\/", "/")


def _escape_json_str(value: str) -> str:
    """Echappe pour insertion entre guillemets JSON (path style template)."""
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )


def _escape_path_for_blob(path: str) -> str:
    """Comme le template : /Telegram/x → \\/Telegram\\/x"""
    p = path if path.startswith("/") else f"/{path}"
    return p.replace("/", "\\/")


def _replace_json_string_field(blob: str, key: str, new_value_escaped: str) -> str:
    """Remplace "key":"…" par "key":"<new_value_escaped>" (1ère occurrence)."""
    pattern = re.compile(rf'("{re.escape(key)}"\s*:\s*")(?:\\.|[^"\\])*(")')
    new_blob, n = pattern.subn(rf"\g<1>{new_value_escaped}\2", blob, count=1)
    if n != 1:
        raise ValueError(f'Champ "{key}" introuvable ou ambigu dans EncryptedConfig')
    return new_blob


def inject_params(
    blob: str,
    *,
    vless_id: str,
    server_name: str,
    host: str,
    path: str,
) -> str:
    blob = _replace_json_string_field(blob, "id", _escape_json_str(vless_id))
    blob = _replace_json_string_field(blob, "serverName", _escape_json_str(server_name))
    blob = _replace_json_string_field(blob, "Host", _escape_json_str(host))
    blob = _replace_json_string_field(blob, "path", _escape_path_for_blob(path))
    return blob


def generate_orange_dark(
    *,
    vless_id: str,
    server_name: str,
    host: str,
    path: str,
    expire_at: datetime,
) -> tuple[bytes, dict[str, Any]]:
    if not TEMPLATE.is_file():
        raise FileNotFoundError(f"Template introuvable: {TEMPLATE}")
    if not ENCRYPT.is_file():
        raise FileNotFoundError(f"Codec chiffrer introuvable: {ENCRYPT}")

    doc = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    wrap, blob = _read_enc_blob(doc)
    new_blob = inject_params(
        blob,
        vless_id=vless_id,
        server_name=server_name,
        host=host,
        path=path,
    )
    wrap["__bytes_utf8__"] = new_blob

    if expire_at.tzinfo is not None:
        expire_ms = int(expire_at.timestamp() * 1000)
    else:
        expire_ms = int(expire_at.replace(tzinfo=timezone.utc).timestamp() * 1000)
    doc["_data"]["encryptedLockedConfig"]["LockedAppConfig"]["ExpiredAtTimestamp"] = expire_ms

    meta = doc.get("_meta") or {}
    meta["outer_url_safe"] = False
    meta["outer_strip_pad"] = False
    meta["outer_int64_positions"] = []
    meta["inner_int64_positions"] = []
    doc["_meta"] = meta

    # Vérifie Crypto dans le même process que Vercel (évite un sous-processus sans site-packages)
    try:
        from Crypto.Cipher import AES  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Module Crypto absent. Ajoute pycryptodome==3.20.0 dans requirements.txt "
            "(racine du repo) et redéploie Vercel (Clear cache si besoin)."
        ) from exc

    import importlib.util
    import io
    from contextlib import redirect_stdout, redirect_stderr

    with tempfile.TemporaryDirectory(prefix="orange_gen_") as td:
        td_path = Path(td)
        dec = td_path / "modifie.json"
        out = td_path / "out.dark"
        dec.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        spec = importlib.util.spec_from_file_location("chiffrer_darktunnel_orange", ENCRYPT)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Impossible de charger {ENCRYPT}")
        mod = importlib.util.module_from_spec(spec)
        # Exécute le module (définit main)
        buf_out, buf_err = io.StringIO(), io.StringIO()
        with redirect_stdout(buf_out), redirect_stderr(buf_err):
            spec.loader.exec_module(mod)
            old_argv = sys.argv[:]
            try:
                sys.argv = [str(ENCRYPT), str(dec), str(out)]
                rc = mod.main()
            finally:
                sys.argv = old_argv
        log_txt = (buf_out.getvalue() + "\n" + buf_err.getvalue()).strip()
        if rc not in (0, None):
            raise RuntimeError(f"chiffrement échoué (code {rc}): {log_txt[-1000:]}")
        if not out.is_file() or out.stat().st_size < 16:
            raise RuntimeError(f"fichier .dark vide après chiffrement. log: {log_txt[-500:]}")
        dark_bytes = out.read_bytes()

    summary = {
        "id": vless_id,
        "serverName": server_name,
        "Host": host,
        "path": path,
        "ExpiredAtTimestamp": expire_ms,
        "encrypt_log": log_txt[-500:],
    }
    return dark_bytes, {"doc": doc, "summary": summary}


_KV_RE = re.compile(
    r"""(?P<key>id|serverName|Host|path|expiry)\s*=\s*(?:"([^"]*)"|'([^']*)'|(\S+))""",
    re.IGNORECASE,
)


def parse_addorange_args(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    key_map = {
        "id": "id",
        "servername": "serverName",
        "host": "Host",
        "path": "path",
        "expiry": "expiry",
    }
    for m in _KV_RE.finditer(text or ""):
        canon = key_map[m.group("key").lower()]
        val = m.group(2) if m.group(2) is not None else (
            m.group(3) if m.group(3) is not None else m.group(4)
        )
        found[canon] = val
    return found
