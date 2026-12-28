"""
chiffrer_nm.py
Chiffre un .txt (produit par dechiffrer_nm.py) en .nm NetMod.

Lit l'en-tête #NM-META, extrait le payload brut qui suit #NM-END,
et chiffre UNIQUEMENT ce payload. L'en-tête n'est jamais chiffré.

Si le .txt n'a pas d'en-tête, utilise des valeurs par défaut.

Usage :
  python chiffrer_nm.py fichier.txt [fichier.nm]
"""

import base64
import sys
from pathlib import Path
from Crypto.Cipher import AES

KEYS = [
    b"<n3t5yn4^n3tm0d>",
    b"_netsyna_netmod_",
    b"nicetrybuddygoon",
]

DEFAULTS = {
    "scheme": "",
    "line_width": "",
    "trailing_nl": "",
    "line_sep": "LF",
    "base64_padding": "true",
    "base64_urlsafe": "false",
    "key_index": "0",
}


def pkcs7_pad(data: bytes) -> bytes:
    pad = AES.block_size - (len(data) % AES.block_size)
    return data + bytes([pad]) * pad


def aes_ecb_encrypt(plaintext: bytes, key: bytes) -> bytes:
    return AES.new(key, AES.MODE_ECB).encrypt(pkcs7_pad(plaintext))


def read_txt(path: Path):
    """Retourne (meta_dict, payload_bytes)."""
    content = path.read_bytes()

    # Détection de l'en-tête, tolérante LF/CRLF
    if content.startswith(b"#NM-META\r\n"):
        nl = b"\r\n"
        start_len = len(b"#NM-META\r\n")
    elif content.startswith(b"#NM-META\n"):
        nl = b"\n"
        start_len = len(b"#NM-META\n")
    else:
        # Pas d'en-tête : tout est payload
        return dict(DEFAULTS), content

    end_marker = nl + b"#NM-END" + nl
    end_idx = content.find(end_marker, start_len)
    if end_idx == -1:
        raise ValueError("Marqueur #NM-END introuvable.")

    meta_block = content[start_len:end_idx]
    meta = dict(DEFAULTS)
    for line in meta_block.split(nl):
        if b"=" in line:
            k, v = line.split(b"=", 1)
            try:
                meta[k.decode("ascii")] = v.decode("ascii")
            except UnicodeDecodeError:
                raise ValueError(f"Meta non-ASCII : {line!r}")

    payload_start = end_idx + len(end_marker)
    payload = content[payload_start:]
    return meta, payload


def build_nm(plaintext: bytes, meta: dict) -> bytes:
    # 1. Chiffrer
    key_idx = int(meta["key_index"])
    if key_idx < 0 or key_idx >= len(KEYS):
        raise ValueError(f"key_index invalide : {key_idx}")
    key = KEYS[key_idx]
    ciphertext = aes_ecb_encrypt(plaintext, key)

    # 2. Base64
    if meta["base64_urlsafe"] == "true":
        b64 = base64.urlsafe_b64encode(ciphertext).decode("ascii")
    else:
        b64 = base64.b64encode(ciphertext).decode("ascii")

    # 3. Padding
    if meta["base64_padding"] != "true":
        b64 = b64.rstrip("=")

    # 4. Découpage en lignes
    lw = meta["line_width"]
    if lw:
        lw = int(lw)
        if lw <= 0:
            raise ValueError(f"line_width invalide : {lw}")
        sep = "\r\n" if meta["line_sep"] == "CRLF" else "\n"
        b64 = sep.join(b64[i:i + lw] for i in range(0, len(b64), lw))

    # 5. Préfixe
    result = meta["scheme"] + b64 if meta["scheme"] else b64

    # 6. Newline final
    tnl = meta["trailing_nl"]
    if tnl == "LF":
        result += "\n"
    elif tnl == "CRLF":
        result += "\r\n"
    elif tnl:
        raise ValueError(f"trailing_nl invalide : {tnl!r}")

    return result.encode("ascii")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python chiffrer_nm.py <fichier.txt> [fichier.nm]")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    if not input_path.is_file():
        print(f"[-] Fichier introuvable : {input_path}")
        sys.exit(1)

    output_path = (
        Path(sys.argv[2]) if len(sys.argv) > 2
        else input_path.with_suffix(".nm")
    )

    try:
        meta, plaintext = read_txt(input_path)
    except Exception as exc:
        print(f"[-] Lecture du .txt échouée : {exc}")
        sys.exit(1)

    if not plaintext:
        print("[-] Payload vide.")
        sys.exit(1)

    try:
        result = build_nm(plaintext, meta)
    except Exception as exc:
        print(f"[-] Chiffrement échoué : {exc}")
        sys.exit(1)

    output_path.write_bytes(result)

    print(f"[+] Source        : {input_path.resolve()}")
    print(f"[+] Clé utilisée  : index {meta['key_index']}")
    print(f"[+] Scheme        : {meta['scheme']!r}")
    print(f"[+] Largeur ligne : {meta['line_width'] or '(aucune)'}")
    print(f"[+] Newline final : {meta['trailing_nl'] or '(aucun)'}")
    print(f"[+] Padding B64   : {meta['base64_padding']}")
    print(f"[+] URL-safe B64  : {meta['base64_urlsafe']}")
    print(f"[+] Plaintext     : {len(plaintext)} octets")
    print(f"[+] Écrit dans    : {output_path.resolve()}")
    print(f"[+] Taille .nm    : {len(result)} octets")


if __name__ == "__main__":
    main()