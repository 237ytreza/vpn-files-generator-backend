#!/usr/bin/env python3
"""generate_ziv - génération .ziv ZIVPN (boîte noire)."""

from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes


__all__ = ["generate_ziv", "SUPPORTED_PROTOCOLS"]


# ---------------------------------------------------------------------------
# Constantes du schéma ZIVPN
# ---------------------------------------------------------------------------

PASSWORD = (
    b"SecurePart1SecurePart2SecurePart3"
    b"SecurePart4SecurePart5"
)
PBKDF2_ITERATIONS = 1_000
KEY_LENGTH = 16
NONCE_LENGTH = 12
TAG_LENGTH = 16
SALT_LENGTH = 32

SUPPORTED_PROTOCOLS = ("ssh", "udp", "slowdns")


# ---------------------------------------------------------------------------
# Mapping tunnelType / drapeaux par protocole
# ---------------------------------------------------------------------------
# Ajustez ces valeurs si votre version de l'application utilise un
# mapping différent. Il suffit de générer un .ziv, de l'importer, et de
# regarder quel mode est effectivement utilisé.

TUNNEL_TYPES: dict[str, str] = {
    "ssh":     "1",   # SSH Direct
    "udp":     "4",   # UDP
    "slowdns": "3",   # SlowDNS
}

# Drapeaux forcés pour chaque protocole (valeurs par défaut cohérentes)
TUNNEL_FLAGS: dict[str, dict[str, str]] = {
    "ssh": {
        "dnsForward": "0",
        "udpForward": "0",
    },
    "udp": {
        "dnsForward": "0",
        "udpForward": "1",
    },
    "slowdns": {
        "dnsForward": "1",
        "udpForward": "0",
    },
}


# ---------------------------------------------------------------------------
# Manipulation des entrées XML
# ---------------------------------------------------------------------------

def _set_entry(xml_text: str, key: str, value: str) -> str:
    """Remplace ou crée l'entrée <entry key="KEY">value</entry>."""
    replacement = f'<entry key="{key}">{value}</entry>'

    pattern = re.compile(
        r'<entry\s+key="' + re.escape(key) + r'">.*?</entry>',
        re.DOTALL,
    )
    new_text, n = pattern.subn(lambda _: replacement, xml_text, count=1)
    if n:
        return new_text

    pattern = re.compile(r'<entry\s+key="' + re.escape(key) + r'"\s*/>')
    new_text, n = pattern.subn(lambda _: replacement, xml_text, count=1)
    if n:
        return new_text

    raise KeyError(f"clé XML introuvable : {key}")


def _try_set_entry(xml_text: str, key: str, value: str) -> str:
    """Comme _set_entry, mais ignore silencieusement une clé absente."""
    try:
        return _set_entry(xml_text, key, value)
    except KeyError:
        return xml_text


def _escape_xml(s: str) -> str:
    """Échappe &, < et > pour insertion dans un contenu XML."""
    return (
        s.replace("&", "&amp;")
         .replace("<", "&lt;")
         .replace(">", "&gt;")
    )


# ---------------------------------------------------------------------------
# Message de configuration (toujours modifié)
# ---------------------------------------------------------------------------

def _build_message(
    protocol: str,
    host: str,
    port: int | None,
    custom_message: str | None,
) -> str:
    """Retourne un message HTML. Toujours non vide, donc toujours modifié."""
    if custom_message is not None:
        return custom_message

    now = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )
    port_txt = f":{port}" if port is not None else ""
    return (
        "<center>"
        f'<h1 style="color:#00ff7f;">Configuration {protocol.upper()}</h1>'
        f"<p>Hôte : <b>{host}{port_txt}</b></p>"
        f'<p style="color:#ffd700;">Généré le {now}</p>'
        "</center>"
    )


# ---------------------------------------------------------------------------
# Application des paramètres par protocole
# ---------------------------------------------------------------------------

def _apply_ssh(
    *,
    host: str,
    port: int | None,
    ssh_allinone: str | None,
    proxy: str | None,
    sni: str | None,
    user: str | None,
    password: str | None,
    entries: dict[str, str],
) -> None:
    entries["sshServer"] = host
    if port is not None:
        entries["sshPortaLocal"] = str(port)

    if ssh_allinone is None and user and password:
        port_part = f":{port}" if port is not None else ""
        ssh_allinone = f"{user}:{password}@{host}{port_part}"
    if ssh_allinone is not None:
        entries["sshAllinOne"] = ssh_allinone

    if proxy is not None:
        entries["proxyRemote"] = proxy
    if sni is not None:
        entries["sniHost"] = sni


def _apply_udp(
    *,
    host: str,
    port: int | None,
    udp_auth: str | None,
    udp_window: int | None,
    udp_resolver: str | None,
    entries: dict[str, str],
) -> None:
    entries["udpserver"] = host
    if udp_auth is not None:
        entries["udpauth"] = udp_auth
    if udp_window is not None:
        entries["udpwindow"] = str(udp_window)
    if udp_resolver is not None:
        entries["udpResolver"] = udp_resolver
    # udpForward est forcé par _apply_tunnel_type


def _apply_slowdns(
    *,
    host: str,
    port: int | None,
    dns_resolver: str | None,
    name_server: str | None,
    custom_dns: int | None,
    custom_dns_value1: str | None,
    custom_dns_value2: str | None,
    boost_slow_dns: int | None,
    entries: dict[str, str],
) -> None:
    port_part = f":{port}" if port is not None else ""
    entries["nameServer"] = (
        name_server if name_server is not None else f"{host}{port_part}"
    )
    if dns_resolver is not None:
        entries["dnsResolver"] = dns_resolver
    if custom_dns is not None:
        entries["customdns"] = str(custom_dns)
    if custom_dns_value1 is not None:
        entries["customdnsvalue1"] = custom_dns_value1
    if custom_dns_value2 is not None:
        entries["customdnsvalue2"] = custom_dns_value2
    if boost_slow_dns is not None:
        entries["boostslowdns"] = str(boost_slow_dns)
    # dnsForward est forcé par _apply_tunnel_type


def _apply_tunnel_type(protocol: str, entries: dict[str, str]) -> None:
    """Force tunnelType et les drapeaux cohérents selon le protocole."""
    entries["tunnelType"] = TUNNEL_TYPES[protocol]
    for key, value in TUNNEL_FLAGS[protocol].items():
        entries[key] = value


# ---------------------------------------------------------------------------
# Chiffrement
# ---------------------------------------------------------------------------

def _derive_key(salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256", PASSWORD, salt, PBKDF2_ITERATIONS, dklen=KEY_LENGTH,
    )


def _encrypt(plaintext: bytes, salt: bytes, nonce: bytes) -> bytes:
    key = _derive_key(salt)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce, mac_len=TAG_LENGTH)
    ciphertext, tag = cipher.encrypt_and_digest(plaintext)
    encrypted = ciphertext + tag
    envelope = ".".join(
        base64.b64encode(part).decode("ascii")
        for part in (salt, nonce, encrypted)
    )
    return envelope.encode("ascii")


# ---------------------------------------------------------------------------
# Fonction principale
# ---------------------------------------------------------------------------

def generate_ziv(
    json_file: str | Path,
    protocol: str,
    host: str,
    port: int | None = None,
    *,
    # --- SSH ---
    ssh_allinone: str | None = None,
    proxy: str | None = None,
    sni: str | None = None,
    user: str | None = None,
    password: str | None = None,
    # --- UDP ---
    udp_auth: str | None = None,
    udp_window: int | None = None,
    udp_resolver: str | None = None,
    # --- Slow DNS ---
    dns_resolver: str | None = None,
    name_server: str | None = None,
    custom_dns: int | None = None,
    custom_dns_value1: str | None = None,
    custom_dns_value2: str | None = None,
    boost_slow_dns: int | None = None,
    # --- Commun ---
    message: str | None = None,
    output: str | Path | None = None,
    return_bytes: bool = False,
    regenerate_keys: bool = True,
    update_json: bool = False,
    save_json: bool = True,
    json_output: str | Path | None = None,
    extra_entries: dict[str, str] | None = None,
    tunnel_type: str | int | None = None,
) -> bytes | Path:
    """Génère un fichier .ziv à partir d'un JSON de configuration.

    Le protocole est passé via `protocol=` et force automatiquement
    `tunnelType` ainsi que `dnsForward` / `udpForward`.

    Parameters
    ----------
    json_file : str | Path
        Fichier JSON d'entrée (produit par decrypt_ziv.py).
    protocol : str
        'ssh', 'udp' ou 'slowdns'.
    host : str
        Hôte cible.
    port : int, optional
        Port du service.
    ssh_allinone, proxy, sni, user, password : optional
        Paramètres SSH.
    udp_auth, udp_window, udp_resolver : optional
        Paramètres UDP.
    dns_resolver, name_server, custom_dns, custom_dns_value1,
    custom_dns_value2, boost_slow_dns : optional
        Paramètres Slow DNS.
    message : str, optional
        Message personnalisé. S'il est omis, un message horodaté est
        généré : `file.msg` est donc toujours modifié.
    output : str | Path, optional
        Chemin du .ziv. Si None, aucun fichier .ziv n'est écrit.
    return_bytes : bool
        Si True, retourne les octets bruts du .ziv.
    regenerate_keys : bool
        Si True (défaut), génère un nouveau sel et un nouveau nonce.
        Si False, réutilise ceux du JSON.
    update_json : bool
        Si True, réécrit aussi le JSON d'entrée.
    save_json : bool
        Si True (défaut), écrit un JSON modifié à côté du .ziv.
    json_output : str | Path, optional
        Chemin explicite du JSON de sortie.
    extra_entries : dict[str, str], optional
        Entrées XML supplémentaires (appliquées après le tunnelType,
        permettent donc d'overrider).
    tunnel_type : str | int, optional
        Force manuellement `tunnelType` (override le mapping interne).

    Returns
    -------
    bytes ou pathlib.Path
        Les octets du .ziv si `return_bytes=True` ou si `output` est None,
        sinon le chemin du fichier écrit.
    """
    json_path = Path(json_file)
    if not json_path.is_file():
        raise FileNotFoundError(f"fichier JSON introuvable : {json_path}")

    protocol = protocol.lower()
    if protocol not in SUPPORTED_PROTOCOLS:
        raise ValueError(
            f"protocole non supporté : {protocol!r} "
            f"(attendu : {', '.join(SUPPORTED_PROTOCOLS)})"
        )

    doc = json.loads(json_path.read_text(encoding="utf-8"))
    if "plaintext_text" not in doc:
        raise ValueError(
            f"le JSON {json_path} ne contient pas 'plaintext_text'"
        )

    text: str = doc["plaintext_text"]
    entries: dict[str, str] = {}

    # 1) Paramètres spécifiques au protocole
    if protocol == "ssh":
        _apply_ssh(
            host=host, port=port,
            ssh_allinone=ssh_allinone, proxy=proxy, sni=sni,
            user=user, password=password,
            entries=entries,
        )
    elif protocol == "udp":
        _apply_udp(
            host=host, port=port,
            udp_auth=udp_auth, udp_window=udp_window,
            udp_resolver=udp_resolver,
            entries=entries,
        )
    elif protocol == "slowdns":
        _apply_slowdns(
            host=host, port=port,
            dns_resolver=dns_resolver, name_server=name_server,
            custom_dns=custom_dns,
            custom_dns_value1=custom_dns_value1,
            custom_dns_value2=custom_dns_value2,
            boost_slow_dns=boost_slow_dns,
            entries=entries,
        )

    # 2) Forcer tunnelType et drapeaux cohérents
    _apply_tunnel_type(protocol, entries)

    # 3) Override manuel éventuel de tunnelType
    if tunnel_type is not None:
        entries["tunnelType"] = str(tunnel_type)

    # 4) Entrées supplémentaires (overrident tout ce qui précède)
    if extra_entries:
        entries.update(extra_entries)

    # 5) Application au XML
    for key, value in entries.items():
        text = _try_set_entry(text, key, value)

    # 6) Message - TOUJOURS écrit
    msg = _build_message(protocol, host, port, message)
    text = _set_entry(text, "file.msg", _escape_xml(msg))

    # 7) Régénération de plaintext_b64
    encoding = doc.get("plaintext_encoding", "utf-8")
    plaintext = text.encode(encoding)
    doc["plaintext_text"] = text
    doc["plaintext_b64"] = base64.b64encode(plaintext).decode("ascii")

    # 8) Sel / nonce
    if regenerate_keys:
        salt = get_random_bytes(SALT_LENGTH)
        nonce = get_random_bytes(NONCE_LENGTH)
    else:
        salt = base64.b64decode(doc["salt_b64"], validate=True)
        nonce = base64.b64decode(doc["nonce_b64"], validate=True)

    doc["salt_b64"] = base64.b64encode(salt).decode("ascii")
    doc["nonce_b64"] = base64.b64encode(nonce).decode("ascii")

    # 9) Métadonnées de génération
    doc["_meta"] = {
        "generated_at": datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat(),
        "protocol": protocol,
        "tunnel_type": entries.get("tunnelType"),
        "host": host,
        "port": port,
        "source_json": str(json_path),
        "output_ziv": str(output) if output else None,
        "regenerate_keys": regenerate_keys,
    }

    # 10) Chiffrement
    raw = _encrypt(plaintext, salt, nonce)

    # 11) Écriture du .ziv
    ziv_path: Path | None = None
    if output is not None:
        ziv_path = Path(output)
        ziv_path.write_bytes(raw)

    # 12) Écriture du JSON modifié
    if save_json:
        if json_output is not None:
            json_out = Path(json_output)
        elif ziv_path is not None:
            json_out = ziv_path.with_suffix(".json")
        else:
            json_out = json_path.with_name(
                json_path.stem + ".generated.json"
            )

        json_out.write_text(
            json.dumps(doc, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # 13) update_json réécrit aussi le JSON d'entrée
    if update_json:
        json_path.write_text(
            json.dumps(doc, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if ziv_path is not None:
        if return_bytes:
            return raw
        return ziv_path

    return raw


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Génère un .ziv à partir d'un JSON de configuration",
    )
    parser.add_argument("json_file", type=Path)
    parser.add_argument("protocol", choices=SUPPORTED_PROTOCOLS)
    parser.add_argument("host")
    parser.add_argument("--port", type=int, default=None)

    parser.add_argument("--ssh-allinone", default=None)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--sni", default=None)
    parser.add_argument("--user", default=None)
    parser.add_argument("--password", default=None)

    parser.add_argument("--udp-auth", default=None)
    parser.add_argument("--udp-window", type=int, default=None)
    parser.add_argument("--udp-resolver", default=None)

    parser.add_argument("--dns-resolver", default=None)
    parser.add_argument("--name-server", default=None)
    parser.add_argument("--custom-dns", type=int, default=None)
    parser.add_argument("--custom-dns-value1", default=None)
    parser.add_argument("--custom-dns-value2", default=None)
    parser.add_argument("--boost-slow-dns", type=int, default=None)

    parser.add_argument("--message", default=None)
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--json-output", default=None)
    parser.add_argument(
        "--no-save-json", action="store_true",
        help="ne pas écrire de JSON modifié",
    )
    parser.add_argument(
        "--update-json", action="store_true",
        help="réécrit aussi le JSON d'entrée",
    )
    parser.add_argument(
        "--tunnel-type", default=None,
        help="force tunnelType (override le mapping automatique)",
    )

    args = parser.parse_args(argv)

    try:
        generate_ziv(
            json_file=args.json_file,
            protocol=args.protocol,
            host=args.host,
            port=args.port,
            ssh_allinone=args.ssh_allinone,
            proxy=args.proxy,
            sni=args.sni,
            user=args.user,
            password=args.password,
            udp_auth=args.udp_auth,
            udp_window=args.udp_window,
            udp_resolver=args.udp_resolver,
            dns_resolver=args.dns_resolver,
            name_server=args.name_server,
            custom_dns=args.custom_dns,
            custom_dns_value1=args.custom_dns_value1,
            custom_dns_value2=args.custom_dns_value2,
            boost_slow_dns=args.boost_slow_dns,
            message=args.message,
            output=args.output,
            save_json=not args.no_save_json,
            json_output=args.json_output,
            update_json=args.update_json,
            tunnel_type=args.tunnel_type,
        )
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f".ziv écrit dans {args.output}")
    if not args.no_save_json:
        json_out = args.json_output or str(
            Path(args.output).with_suffix(".json")
        )
        print(f"JSON écrit dans {json_out}")
    if args.update_json:
        print(f"JSON d'entrée mis à jour : {args.json_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())