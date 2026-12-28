"""
dechiffrer_nm.py
Déchiffre un fichier .nm NetMod et écrit un .txt contenant :
  - un en-tête #NM-META (non chiffré) décrivant le format
  - le plaintext brut (à chiffrer plus tard)

Usage :
  python dechiffrer_nm.py fichier.nm [fichier.txt]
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

SCHEMES = (
    "nm-vmess://", "nm-vless://", "nm-dns://", "nm-trojan://",
    "nm-ssh://", "nm-ssr://", "nm-ss://", "nm-xray-json://",
)


def pkcs7_unpad(data: bytes) -> bytes:
    if not data:
        raise ValueError("Données vides")
    pad = data[-1]
    if pad == 0 or pad > AES.block_size:
        raise ValueError(f"Padding invalide : {pad}")
    if not all(b == pad for b in data[-pad:]):
        raise ValueError("Octets de padding invalides")
    return data[:-pad]


def aes_ecb_decrypt(ciphertext: bytes, key: bytes) -> bytes:
    if len(ciphertext) == 0 or len(ciphertext) % AES.block_size != 0:
        raise ValueError(f"Taille ciphertext invalide : {len(ciphertext)}")
    return pkcs7_unpad(AES.new(key, AES.MODE_ECB).decrypt(ciphertext))


def b64_clean(s: str) -> str:
    return "".join(s.split())


def b64_decode(s: str, urlsafe: bool) -> bytes:
    s = b64_clean(s)
    s += "=" * (-len(s) % 4)
    if urlsafe:
        return base64.urlsafe_b64decode(s)
    return base64.b64decode(s, validate=True)


def detect_format(text: str):
    """Analyse le .nm et retourne (params_dict, b64_body)."""
    # 1. Newline final
    trailing_nl = ""
    if text.endswith("\r\n"):
        trailing_nl = "CRLF"
        text = text[:-2]
    elif text.endswith("\n"):
        trailing_nl = "LF"
        text = text[:-1]

    # 2. Préfixe de schéma
    scheme = ""
    for s in SCHEMES:
        if text.startswith(s):
            scheme = s
            text = text[len(s):]
            break

    # 3. Séparateur de ligne interne
    if "\r\n" in text:
        line_sep = "CRLF"
        normalized = text.replace("\r\n", "\n")
    else:
        line_sep = "LF"
        normalized = text

    # 4. Largeur de ligne
    lines = normalized.split("\n")
    if len(lines) > 1 and lines[0]:
        line_width = str(len(lines[0]))
    else:
        line_width = ""

    # 5. Base64 : padding et URL-safe
    b64_body = b64_clean(normalized)
    has_padding = b64_body.endswith("=")
    urlsafe = ("-" in b64_body) or ("_" in b64_body)

    return {
        "scheme": scheme,
        "line_width": line_width,
        "trailing_nl": trailing_nl,
        "line_sep": line_sep,
        "base64_padding": "true" if has_padding else "false",
        "base64_urlsafe": "true" if urlsafe else "false",
    }, b64_body


def build_meta(meta: dict) -> bytes:
    order = ("scheme", "line_width", "trailing_nl", "line_sep",
             "base64_padding", "base64_urlsafe", "key_index")
    lines = ["#NM-META"]
    for k in order:
        lines.append(f"{k}={meta[k]}")
    lines.append("#NM-END")
    return "\n".join(lines).encode("ascii") + b"\n"


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python dechiffrer_nm.py <fichier.nm> [fichier.txt]")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    if not input_path.is_file():
        print(f"[-] Fichier introuvable : {input_path}")
        sys.exit(1)

    output_path = (
        Path(sys.argv[2]) if len(sys.argv) > 2
        else input_path.with_suffix(".txt")
    )

    raw = input_path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        print("[-] Le fichier .nm n'est pas de l'ASCII valide.")
        sys.exit(1)

    params, b64_body = detect_format(text)

    urlsafe = params["base64_urlsafe"] == "true"
    try:
        ciphertext = b64_decode(b64_body, urlsafe=urlsafe)
    except Exception as exc:
        print(f"[-] Base64 invalide : {exc}")
        sys.exit(1)

    plaintext = None
    used_key = None
    last_err = None
    for i, key in enumerate(KEYS):
        try:
            plaintext = aes_ecb_decrypt(ciphertext, key)
            used_key = i
            break
        except Exception as exc:
            last_err = exc
            continue

    if plaintext is None:
        print(f"[-] Aucune clé n'a fonctionné. Dernière erreur : {last_err}")
        sys.exit(1)

    params["key_index"] = str(used_key)

    header = build_meta(params)
    output_path.write_bytes(header + plaintext)

    print(f"[+] Source        : {input_path.resolve()}")
    print(f"[+] Clé utilisée  : index {used_key} ({KEYS[used_key].decode('ascii')})")
    print(f"[+] Scheme        : {params['scheme']!r}")
    print(f"[+] Largeur ligne : {params['line_width'] or '(aucune)'}")
    print(f"[+] Newline final : {params['trailing_nl'] or '(aucun)'}")
    print(f"[+] Padding B64   : {params['base64_padding']}")
    print(f"[+] URL-safe B64  : {params['base64_urlsafe']}")
    print(f"[+] Plaintext     : {len(plaintext)} octets")
    print(f"[+] Écrit dans    : {output_path.resolve()}")


if __name__ == "__main__":
    main()