"""
chiffrer.py
Chiffre un JSON produit par dechiffrer.py et reproduit le fichier original.

Sortie : <stem>_reencrypte.dark

Usage :
  python chiffrer.py fichier_dechiffre.json
  python chiffrer.py fichier_dechiffre.json sortie.dark
  python chiffrer.py                         (utilise test1_dechiffre.json)
"""

import json
import base64
import sys
from pathlib import Path
from typing import Any, Optional, Dict

from Crypto.Cipher import AES
import msgpack

DEFAULT_INPUT = "test1_dechiffre.json"
DEFAULT_OUTPUT_EXT = ".dark"

KEY_256 = b"$B&E)H@McQfThWmZq4t7w!z%C*F-JaNd"
KEY_192 = b"F)J@NcRfUjXn2r4u7x!A%D*G"
IV = bytes.fromhex("232e39185523184a5723586242200e05")


# ---------------------------------------------------------------------------
# Crypto
# ---------------------------------------------------------------------------

def aes_enc(data: bytes, key: bytes) -> bytes:
    return AES.new(key, AES.MODE_CFB, iv=IV, segment_size=128).encrypt(data)


# ---------------------------------------------------------------------------
# Re-encodage récursif "Encrypted*"
# ---------------------------------------------------------------------------

def encrypt_recursive(value: Any, key: bytes) -> Any:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if (isinstance(k, str) and k.startswith("Encrypted")
                    and isinstance(v, (bytes, bytearray))):
                out[k] = aes_enc(bytes(v), key)
            else:
                out[k] = encrypt_recursive(v, key)
        return out
    if isinstance(value, list):
        return [encrypt_recursive(v, key) for v in value]
    return value


# ---------------------------------------------------------------------------
# Reconstruction des bytes depuis les marqueurs
# ---------------------------------------------------------------------------

def marker_to_bytes(d: dict) -> Optional[bytes]:
    if not isinstance(d, dict) or len(d) != 1:
        return None
    if "__bytes_utf8__" in d:
        return d["__bytes_utf8__"].encode("utf-8")
    if "__bytes_hex__" in d:
        try:
            return bytes.fromhex(d["__bytes_hex__"])
        except ValueError:
            return None
    return None


def make_restorable(value: Any) -> Any:
    if isinstance(value, dict):
        b = marker_to_bytes(value)
        if b is not None:
            return b
        return {k: make_restorable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [make_restorable(v) for v in value]
    return value


# ---------------------------------------------------------------------------
# Patch int64 (0xcf -> 0xd3 aux positions enregistrées)
# ---------------------------------------------------------------------------

def apply_int64_patch(data: bytes, positions: list) -> bytes:
    out = bytearray(data)
    patched = 0
    if positions:
        for pos in positions:
            if pos < len(out) - 8 and out[pos] == 0xcf:
                out[pos] = 0xd3
                patched += 1
    # Auto-détection intelligente si la structure a changé (offsets décalés)
    # Dans Dark Tunnel, ExpiredAtTimestamp est toujours sérialisé en int64 signé (0xd3)
    needle = b"ExpiredAtTimestamp" + bytes([0xcf])
    idx = 0
    while True:
        idx = out.find(needle, idx)
        if idx == -1:
            break
        pos = idx + len(b"ExpiredAtTimestamp")
        out[pos] = 0xd3
        patched += 1
        idx = pos + 1
    return bytes(out)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def default_output_name(input_path: Path) -> Path:
    """
    Génère <stem>_reencrypte.dark à côté du fichier source.
    Si le stem finit par '_dechiffre', on le retire pour éviter
    'test1_dechiffre_reencrypte.dark'.
    """
    stem = input_path.stem
    if stem.endswith("_dechiffre"):
        stem = stem[:-len("_dechiffre")]
    return input_path.with_name(stem + "_reencrypte" + DEFAULT_OUTPUT_EXT)


def main() -> int:
    # Arguments
    if len(sys.argv) > 1:
        input_path = Path(sys.argv[1])
    else:
        input_path = Path(DEFAULT_INPUT)

    if not input_path.is_file():
        print(f"[-] Fichier introuvable : {input_path.resolve()}")
        print(f"    Usage: python {Path(sys.argv[0]).name} <fichier.json> [sortie.dark]")
        return 1

    if len(sys.argv) > 2:
        output_path = Path(sys.argv[2])
    else:
        output_path = default_output_name(input_path)

    with input_path.open("r", encoding="utf-8") as fh:
        doc = json.load(fh)

    meta = doc["_meta"]
    data = make_restorable(doc["_data"])

    # ---------------------------------------------------------------------
    # Reconstruction du body JSON
    # ---------------------------------------------------------------------
    outer = data
    outer_unpacked = outer["encryptedLockedConfig"]

    # Re-encodage des champs Encrypted* (inner)
    if meta.get("inner_msgpack_opts") is not None and "EncryptedLockedConfig" in outer_unpacked:
        inner_dec = outer_unpacked["EncryptedLockedConfig"]
        inner_enc = encrypt_recursive(inner_dec, KEY_192)
        inner_packed = msgpack.packb(
            inner_enc,
            use_bin_type=meta["inner_msgpack_opts"]["use_bin_type"],
            use_single_float=meta["inner_msgpack_opts"]["use_single_float"],
            datetime=meta["inner_msgpack_opts"]["datetime"],
        )
        inner_packed = apply_int64_patch(
            inner_packed, meta.get("inner_int64_positions", [])
        )
        inner_ct = aes_enc(inner_packed, KEY_192)
        outer_unpacked["EncryptedLockedConfig"] = inner_ct

    # Repack outer
    outer_packed = msgpack.packb(
        outer_unpacked,
        use_bin_type=meta["outer_msgpack_opts"]["use_bin_type"],
        use_single_float=meta["outer_msgpack_opts"]["use_single_float"],
        datetime=meta["outer_msgpack_opts"]["datetime"],
    )
    outer_packed = apply_int64_patch(
        outer_packed, meta.get("outer_int64_positions", [])
    )

    # Chiffrer
    outer_ct = aes_enc(outer_packed, KEY_256)

    # Base64 de l'enveloppe
    new_env_b64 = base64.urlsafe_b64encode(outer_ct).decode("ascii")
    if meta["inner_strip_pad"]:
        new_env_b64 = new_env_b64.rstrip("=")
    outer["encryptedLockedConfig"] = new_env_b64

    # ---------------------------------------------------------------------
    # Sérialisation JSON
    # ---------------------------------------------------------------------
    json_style = meta["json_style"]
    json_sep = tuple(json_style["separators"]) if json_style["separators"] else None
    new_json = json.dumps(
        outer,
        ensure_ascii=json_style["ensure_ascii"],
        separators=json_sep,
        indent=json_style["indent"],
    )

    # ---------------------------------------------------------------------
    # Base64 du body
    # ---------------------------------------------------------------------
    if meta["outer_url_safe"]:
        new_body = base64.urlsafe_b64encode(new_json.encode("utf-8")).decode("ascii")
    else:
        new_body = base64.b64encode(new_json.encode("utf-8")).decode("ascii")
    if meta["outer_strip_pad"]:
        new_body = new_body.rstrip("=")
    if meta["line_width"]:
        new_body = "\n".join(
            new_body[i:i + meta["line_width"]]
            for i in range(0, len(new_body), meta["line_width"])
        )

    # ---------------------------------------------------------------------
    # Assemblage final
    # ---------------------------------------------------------------------
    result = new_body
    if meta["scheme"]:
        result = f"{meta['scheme']}://{result}"
    if meta["trailing_nl"]:
        result += meta["trailing_nl"]

    output_path.write_bytes(result.encode("ascii"))

    print(f"[+] Source        : {input_path.name}")
    print(f"[+] Scheme        : {meta['scheme']!r}")
    print(f"[+] Line width    : {meta['line_width']}")
    print(f"[+] Trailing NL   : {meta['trailing_nl']!r}")
    print(f"[+] Patch int64   : outer={len(meta.get('outer_int64_positions', []))}, "
          f"inner={len(meta.get('inner_int64_positions', []))}")
    print(f"[+] Écrit dans    : {output_path.resolve()}")
    print(f"[+] Taille        : {len(result)} octets")

    return 0


if __name__ == "__main__":
    sys.exit(main())
