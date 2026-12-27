from __future__ import annotations

import copy
import json
from typing import Any

from app.plugins.base import VPNProfile
from .fields import GenerationFields


class FieldMappingError(ValueError):
    pass


def _same_type(original: Any, new_value: Any) -> Any:
    """Force new_value into the same Python type as original (str/int/float/bool)."""
    if original is None:
        return new_value
    if isinstance(original, bool):
        if isinstance(new_value, bool):
            return new_value
        return bool(new_value)
    if isinstance(original, int) and not isinstance(original, bool):
        try:
            return int(new_value)
        except (TypeError, ValueError):
            return original
    if isinstance(original, float):
        try:
            return float(new_value)
        except (TypeError, ValueError):
            return original
    if isinstance(original, str):
        return str(new_value)
    return new_value


def _set_bytes_marker(container: dict[str, Any], key: str, value: str) -> None:
    """Preserve Dark Tunnel marker format: {"__bytes_utf8__": "..."} or {"__bytes_hex__": "..."}."""
    current = container.get(key)
    if isinstance(current, dict) and "__bytes_hex__" in current:
        # Keep hex marker key shape but store utf8 content when we inject text fields
        container[key] = {"__bytes_utf8__": str(value)}
    elif isinstance(current, dict) and "__bytes_utf8__" in current:
        container[key] = {"__bytes_utf8__": str(value)}
    else:
        container[key] = {"__bytes_utf8__": str(value)}


def _map_ehi(values: dict[str, Any], fields: GenerationFields) -> None:
    """EHI : uniquement payload, SNI, configMessage, expiration.

    Les paramètres SSH (overwriteServerData) restent ceux du template
    d'origine — ne jamais les écraser.
    """
    if fields.payload:
        values["payload"] = _same_type(values.get("payload", ""), fields.payload)
    if fields.sni:
        values["sniHostname"] = _same_type(values.get("sniHostname", ""), fields.sni)
    if fields.message:
        values["configMessage"] = _same_type(values.get("configMessage", ""), fields.message)
    if fields.expiry_timestamp:
        values["configExpiryTimestamp"] = _same_type(
            values.get("configExpiryTimestamp", 0), fields.expiry_timestamp
        )
    # overwriteServerData / SSH : intentionnellement non modifiés


def _map_darktunnel(values: dict[str, Any], fields: GenerationFields) -> None:
    data = values.get("_data")
    if not isinstance(data, dict):
        raise FieldMappingError("Dark Tunnel _data manquant")
    envelope = data.get("encryptedLockedConfig")
    if not isinstance(envelope, dict):
        raise FieldMappingError("Dark Tunnel encryptedLockedConfig manquant")
    root = envelope
    nested = envelope.get("EncryptedLockedConfig")
    if isinstance(nested, dict) and "InjectConfig" not in nested:
        root = nested
    enc = root.get("EncryptedLockedConfig")
    if not isinstance(enc, dict):
        raise FieldMappingError("Structure Dark Tunnel EncryptedLockedConfig introuvable")
    inject = enc.get("InjectConfig", {})
    ssh = enc.get("SshConfig", {})
    if not isinstance(inject, dict) or not isinstance(ssh, dict):
        raise FieldMappingError("Structure Dark Tunnel protégée introuvable")
    for key, value in {
        "EncryptedPayload": fields.payload,
        "EncryptedServerNameIndication": fields.sni,
    }.items():
        if value:
            _set_bytes_marker(inject, key, value)
    for key, value in {
        "EncryptedHost": fields.ssh_host,
        "EncryptedPort": fields.ssh_port,
        "EncryptedUsername": fields.ssh_username,
        "EncryptedPassword": fields.ssh_password,
    }.items():
        if value:
            _set_bytes_marker(ssh, key, value)
    locked = root.get("LockedAppConfig")
    if isinstance(locked, dict):
        if fields.message:
            _set_bytes_marker(locked, "Message", fields.message)
        if fields.expiry_timestamp:
            # Template uses int milliseconds or seconds; keep int type
            ts = fields.expiry_timestamp
            if ts < 10_000_000_000:
                ts = ts * 1000
            locked["ExpiredAtTimestamp"] = _same_type(
                locked.get("ExpiredAtTimestamp", 0), ts
            )


def _split_netmod(plaintext: str) -> tuple[str, dict[str, Any]]:
    marker = "#NM-END"
    if marker not in plaintext:
        raise FieldMappingError("En-tête #NM-END manquant dans le template NetMod")
    idx = plaintext.index(marker) + len(marker)
    # Preserve exact newline after marker
    prefix = plaintext[:idx]
    body = plaintext[idx:]
    if body.startswith("\r\n"):
        prefix += "\r\n"
        body = body[2:]
    elif body.startswith("\n"):
        prefix += "\n"
        body = body[1:]
    try:
        return prefix, json.loads(body)
    except json.JSONDecodeError as exc:
        raise FieldMappingError("JSON NetMod déchiffré invalide") from exc


def _map_netmod_obj(obj: dict[str, Any], fields: GenerationFields) -> dict[str, Any]:
    rr = obj.get("RR")
    if isinstance(rr, dict) and "placement" in rr:
        # Preserve an existing canonical value; remove only the legacy alias.
        if "Placement" not in rr:
            rr["Placement"] = rr["placement"]
        del rr["placement"]
    payload = obj.setdefault("Payload", {})
    sni = obj.setdefault("SNI", {})
    ssh_list = obj.setdefault("SSH", [{}])
    if not isinstance(ssh_list, list) or not ssh_list:
        ssh_list = [{}]
        obj["SSH"] = ssh_list
    ssh = ssh_list[0]
    if not isinstance(ssh, dict):
        raise FieldMappingError("SSH NetMod invalide")
    if fields.payload:
        payload["Value"] = _same_type(payload.get("Value", ""), fields.payload)
    if fields.sni is not None and fields.sni != "":
        sni["Value"] = _same_type(sni.get("Value", ""), fields.sni)
    if fields.message:
        obj["Note"] = _same_type(obj.get("Note", ""), fields.message)
    if fields.expiry_timestamp:
        from datetime import datetime, timezone
        expiry = datetime.fromtimestamp(fields.expiry_timestamp, tz=timezone.utc)
        # Format identique au template: j/m/aaaa sans zero-padding
        obj["Expire"] = _same_type(obj.get("Expire", ""), f"{expiry.day}/{expiry.month}/{expiry.year}")
    mapping = {
        "Host": fields.ssh_host,
        "Port": fields.ssh_port,
        "User": fields.ssh_username,
        "Pass": fields.ssh_password,
        "Remark": fields.ssh_remark,
    }
    for key, value in mapping.items():
        if value:
            if key == "Host":
                value = value.rstrip("\r\n")
            ssh[key] = _same_type(ssh.get(key, ""), value)
    return obj


def map_netmod_plaintext(plaintext: str, fields: GenerationFields) -> str:
    """Modifie le plaintext NetMod en conservant l'en-tête #NM-META et le style JSON compact."""
    prefix, obj = _split_netmod(plaintext)
    # Imported templates may still carry base64_padding=false. Normalize
    # generation metadata without changing the protected encryption script.
    lines = prefix.splitlines(keepends=True)
    found_padding = False
    for index, line in enumerate(lines):
        if line.startswith("base64_padding="):
            newline = "\r\n" if line.endswith("\r\n") else "\n"
            lines[index] = "base64_padding=true" + newline
            found_padding = True
    if not found_padding:
        for index, line in enumerate(lines):
            if line.rstrip("\r\n") == "#NM-END":
                newline = "\r\n" if line.endswith("\r\n") else "\n"
                lines.insert(index, "base64_padding=true" + newline)
                break
    prefix = "".join(lines)
    obj = _map_netmod_obj(obj, fields)
    # separators identiques au template original (compact, sans espaces)
    # Échapper les / comme le template d'origine (\/) pour maximiser la compatibilité app
    body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    body = body.replace("/", r"\/")
    return prefix + body


def _map_hat(values: dict[str, Any], fields: GenerationFields) -> None:
    """HA Tunnel : uniquement payload, SNI, message et date d'expiration.

    Les paramètres SSH (primary_host, override_primary_host, server_port)
    ne sont JAMAIS modifiés et restent strictement ceux du template.
    """
    pv5 = values.get("profilev5")
    if not isinstance(pv5, dict):
        raise FieldMappingError("HA Tunnel profilev5 manquant")
    extras = values.setdefault("protextras", {})

    # 1. Payload
    if fields.payload:
        pv5["custom_payload"] = _same_type(pv5.get("custom_payload", ""), fields.payload)

    # 2. SNI
    if fields.sni:
        pv5["custom_sni"] = _same_type(pv5.get("custom_sni", ""), fields.sni)
        pv5["custom_host"] = _same_type(pv5.get("custom_host", ""), fields.sni)

    # 3. Message de configuration
    if fields.message:
        values["descriptionv5"] = _same_type(values.get("descriptionv5", ""), fields.message)

    # 4. Date d'expiration
    if fields.expiry_timestamp:
        ts = int(fields.expiry_timestamp)
        if ts < 10_000_000_000:
            ts *= 1000
        extras["expiry"] = True
        extras["expiry_value"] = _same_type(extras.get("expiry_value", 0), ts)

    # Sécurité : aucun mot de passe de verrouillage
    extras["password"] = False



def apply_fields(profile: VPNProfile, fields: GenerationFields) -> VPNProfile:
    if profile.vpn_type == "ehi":
        if not isinstance(profile.values, dict):
            raise FieldMappingError("EHI profile doit être un objet")
        _map_ehi(profile.values, fields)
    elif profile.vpn_type == "darktunnel":
        if not isinstance(profile.values, dict):
            raise FieldMappingError("Dark Tunnel profile doit être un objet")
        _map_darktunnel(profile.values, fields)
    elif profile.vpn_type == "netmod":
        if not isinstance(profile.values, dict) or not isinstance(profile.values.get("plaintext"), str):
            raise FieldMappingError("NetMod profile doit contenir plaintext")
        profile.values["plaintext"] = map_netmod_plaintext(profile.values["plaintext"], fields)
    elif profile.vpn_type == "hat":
        if not isinstance(profile.values, dict):
            raise FieldMappingError("HA Tunnel profile doit être un objet")
        _map_hat(profile.values, fields)
    else:
        raise FieldMappingError(f"VPN non supporté: {profile.vpn_type}")
    return profile
