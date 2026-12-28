"""
dechiffrer.py
Déchiffre un fichier .txt/.nm Ytreza et écrit un JSON lisible + réversible.

Sortie : <input>_dechiffre.json
  {
    "_meta": { ... options de formatage et de chiffrement ... },
    "_data": { ... structure Python avec bytes marqués ... }
  }

Usage :
  python dechiffrer.py fichier.txt
  python dechiffrer.py fichier.txt sortie.json
  python dechiffrer.py                      (utilise test1.txt par défaut)
"""

import json
import base64
import sys
from pathlib import Path
from typing import Any, Optional, Tuple, List

from Crypto.Cipher import AES
import msgpack

DEFAULT_INPUT = "test1.txt"

KEY_256 = b"$B&E)H@McQfThWmZq4t7w!z%C*F-JaNd"
KEY_192 = b"F)J@NcRfUjXn2r4u7x!A%D*G"
IV = bytes.fromhex("232e39185523184a5723586242200e05")


# ---------------------------------------------------------------------------
# Crypto
# ---------------------------------------------------------------------------

def aes_dec(data: bytes, key: bytes) -> bytes:
    return AES.new(key, AES.MODE_CFB, iv=IV, segment_size=128).decrypt(data)


def b64_decode_ytreza(s: str) -> bytes:
    s = "".join(s.split())
    s = s.replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    return base64.b64decode(s, validate=True)


# ---------------------------------------------------------------------------
# Décryptage récursif des champs "Encrypted*"
# ---------------------------------------------------------------------------

def decrypt_recursive(value: Any, key: bytes) -> Any:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if (isinstance(k, str) and k.startswith("Encrypted")
                    and isinstance(v, (bytes, bytearray))):
                try:
                    out[k] = aes_dec(bytes(v), key)
                except Exception:
                    out[k] = bytes(v)
            else:
                out[k] = decrypt_recursive(v, key)
        return out
    if isinstance(value, list):
        return [decrypt_recursive(v, key) for v in value]
    return value


# ---------------------------------------------------------------------------
# Détection msgpack (avec positions int64)
# ---------------------------------------------------------------------------

MSGPACK_OPTS_COMBOS = []
for _raw in (False, True):
    for _ts in (0, 1, 2, 3):
        for _bin in (True, False):
            for _single in (False, True):
                for _dt in (False, True):
                    MSGPACK_OPTS_COMBOS.append((_raw, _ts, _bin, _single, _dt))


def find_int64_positions(original: bytes, repacked: bytes) -> List[int]:
    if len(original) != len(repacked):
        return []
    positions = []
    i = 0
    while i < len(original) - 8:
        if original[i] == 0xd3 and repacked[i] == 0xcf:
            if original[i+1:i+9] == repacked[i+1:i+9]:
                positions.append(i)
                i += 9
                continue
        i += 1
    return positions


def try_unpack_and_repack(data: bytes):
    for raw, ts, use_bin, use_single, dt in MSGPACK_OPTS_COMBOS:
        try:
            obj = msgpack.unpackb(
                data, raw=raw, strict_map_key=False, timestamp=ts,
            )
        except Exception:
            continue
        try:
            packed = msgpack.packb(
                obj, use_bin_type=use_bin,
                use_single_float=use_single, datetime=dt,
            )
        except Exception:
            continue

        opts = {
            "raw": raw,
            "timestamp": ts,
            "use_bin_type": use_bin,
            "use_single_float": use_single,
            "datetime": dt,
        }

        if packed == data:
            return obj, opts, []

        positions = find_int64_positions(data, packed)
        if positions:
            patched = bytearray(packed)
            for p in positions:
                patched[p] = 0xd3
            if bytes(patched) == data:
                return obj, opts, positions

    return None


# ---------------------------------------------------------------------------
# Détection JSON
# ---------------------------------------------------------------------------

def find_json_style(original: str):
    try:
        obj = json.loads(original)
    except Exception:
        return None
    candidates = [
        (False, (",", ":"), None),
        (True,  (",", ":"), None),
        (False, None, None),
        (True,  None, None),
        (False, None, 2),
        (True,  None, 2),
        (False, None, 4),
        (True,  None, 4),
    ]
    for ascii_flag, seps, indent in candidates:
        try:
            rebuilt = json.dumps(obj, ensure_ascii=ascii_flag,
                                  separators=seps, indent=indent)
            if rebuilt == original:
                return (ascii_flag, seps, indent)
        except Exception:
            continue
    return None


# ---------------------------------------------------------------------------
# Encodage des bytes pour le JSON
# ---------------------------------------------------------------------------

def bytes_to_marker(b: bytes) -> dict:
    try:
        text = b.decode("utf-8")
        if all(c.isprintable() or c in "\n\r\t" for c in text):
            return {"__bytes_utf8__": text}
    except UnicodeDecodeError:
        pass
    return {"__bytes_hex__": b.hex()}


def make_displayable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: make_displayable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [make_displayable(v) for v in value]
    if isinstance(value, (bytes, bytearray)):
        return bytes_to_marker(bytes(value))
    return value


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def default_output_name(input_path: Path) -> Path:
    """Génère <stem>_dechiffre.json à côté du fichier source."""
    return input_path.with_name(input_path.stem + "_dechiffre.json")


def main() -> int:
    # Arguments
    if len(sys.argv) > 1:
        input_path = Path(sys.argv[1])
    else:
        input_path = Path(DEFAULT_INPUT)

    if not input_path.is_file():
        print(f"[-] Fichier introuvable : {input_path.resolve()}")
        print(f"    Usage: python {Path(sys.argv[0]).name} <fichier> [sortie.json]")
        return 1

    if len(sys.argv) > 2:
        output_path = Path(sys.argv[2])
    else:
        output_path = default_output_name(input_path)

    raw = input_path.read_bytes()
    print(f"[+] Fichier : {input_path.name} ({len(raw)} octets)")

    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        print("[-] Le fichier d'entrée n'est pas de l'ASCII valide.")
        return 1

    trailing_nl = ""
    if text.endswith("\r\n"):
        trailing_nl = "\r\n"; text = text[:-2]
    elif text.endswith("\n"):
        trailing_nl = "\n"; text = text[:-1]

    scheme = None
    if "://" in text:
        scheme, text = text.split("://", 1)

    lines = text.split("\n")
    line_width = len(lines[0]) if len(lines) > 1 else None
    b64_body = "".join(text.split())

    # Body
    outer = None
    used_url_safe_outer = False
    json_str = ""
    for url_safe in (False, True):
        try:
            s = b64_body
            if url_safe:
                s = s.replace("-", "+").replace("_", "/")
            s2 = s + "=" * (-len(s) % 4)
            decoded = base64.b64decode(s2, validate=True).decode("utf-8")
            candidate = json.loads(decoded)
            if "encryptedLockedConfig" in candidate:
                outer = candidate
                used_url_safe_outer = url_safe
                json_str = decoded
                break
        except Exception:
            continue

    if outer is None:
        print("[-] Impossible de décoder le body en JSON.")
        return 1

    outer_strip_pad = not b64_body.endswith("=")

    # Inner base64
    enc_outer_b64 = outer["encryptedLockedConfig"]
    inner_strip_pad = not "".join(enc_outer_b64.split()).endswith("=")
    enc_outer = b64_decode_ytreza(enc_outer_b64)

    # Outer msgpack
    outer_msgpack = aes_dec(enc_outer, KEY_256)
    res = try_unpack_and_repack(outer_msgpack)
    if res is None:
        print("[-] Aucune option msgpack ne round-trip sur l'extérieur.")
        return 1
    outer_unpacked, outer_opts, outer_positions = res

    # Inner msgpack
    inner_opts = None
    inner_positions = []
    if "EncryptedLockedConfig" in outer_unpacked:
        inner_ct = bytes(outer_unpacked["EncryptedLockedConfig"])
        inner_msgpack = aes_dec(inner_ct, KEY_192)
        res_in = try_unpack_and_repack(inner_msgpack)
        if res_in is None:
            print("[-] Aucune option msgpack ne round-trip sur l'intérieur.")
            return 1
        inner_unpacked, inner_opts, inner_positions = res_in
        decrypted_inner = decrypt_recursive(inner_unpacked, KEY_192)
        outer_unpacked["EncryptedLockedConfig"] = decrypted_inner

    outer["encryptedLockedConfig"] = outer_unpacked

    # JSON style
    json_style = find_json_style(json_str)
    if json_style is None:
        print("[-] Aucun style JSON ne reproduit exactement la chaîne d'origine.")
        return 1
    json_ascii, json_sep, json_indent = json_style

    # Construction de la sortie
    doc = {
        "_meta": {
            "version": 1,
            "source_file": input_path.name,
            "scheme": scheme,
            "line_width": line_width,
            "trailing_nl": trailing_nl,
            "outer_url_safe": used_url_safe_outer,
            "outer_strip_pad": outer_strip_pad,
            "inner_strip_pad": inner_strip_pad,
            "json_style": {
                "ensure_ascii": json_ascii,
                "separators": list(json_sep) if json_sep else None,
                "indent": json_indent,
            },
            "outer_msgpack_opts": outer_opts,
            "inner_msgpack_opts": inner_opts,
            "outer_int64_positions": outer_positions,
            "inner_int64_positions": inner_positions,
        },
        "_data": make_displayable(outer),
    }

    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)

    print(f"[+] Scheme        : {scheme!r}")
    print(f"[+] Line width    : {line_width}")
    print(f"[+] Trailing NL   : {trailing_nl!r}")
    print(f"[+] Outer msgpack : {outer_opts}")
    print(f"[+] Inner msgpack : {inner_opts}")
    print(f"[+] Style JSON    : ensure_ascii={json_ascii}, "
          f"separators={json_sep}, indent={json_indent}")
    print(f"[+] Patch int64   : outer={len(outer_positions)} position(s), "
          f"inner={len(inner_positions)} position(s)")
    print(f"\n[+] Écrit dans : {output_path.resolve()}")

    return 0


if __name__ == "__main__":
    sys.exit(main())