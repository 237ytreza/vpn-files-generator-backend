"""Envoi réel des emails via Brevo (codes de vérification, réinitialisation).

API: POST https://api.brevo.com/v3/smtp/email
Sans BREVO_API_KEY valide, l'envoi échoue et l'erreur est journalisée.
"""
from __future__ import annotations

import asyncio
import json
import logging
import urllib.error
import urllib.request

from app.core.config import settings

log = logging.getLogger("email_service")

_BREVO_URL = "https://api.brevo.com/v3/smtp/email"

_TEXTS = {
    "fr": {
        "verify_subject": "Votre code de vérification — VPN Files Generator",
        "verify_body": (
            "<p>Bonjour,</p>"
            "<p>Votre code de vérification est : <b style='font-size:18px'>{code}</b></p>"
            "<p>Il expire dans quelques minutes. Si vous n'avez pas créé de compte, ignorez cet e-mail.</p>"
            "<p>— VPN Files Generator</p>"
        ),
        "reset_subject": "Réinitialisation de votre mot de passe — VPN Files Generator",
        "reset_body": (
            "<p>Bonjour,</p>"
            "<p>Voici votre code de réinitialisation :<br><b style='font-size:18px'>{token}</b></p>"
            "<p>Valable une durée limitée. Si vous n'avez rien demandé, ignorez cet e-mail.</p>"
            "<p>— VPN Files Generator</p>"
        ),
    },
    "en": {
        "verify_subject": "Your verification code — VPN Files Generator",
        "verify_body": (
            "<p>Hello,</p>"
            "<p>Your verification code is: <b style='font-size:18px'>{code}</b></p>"
            "<p>It expires in a few minutes. If you did not create an account, ignore this email.</p>"
            "<p>— VPN Files Generator</p>"
        ),
        "reset_subject": "Reset your password — VPN Files Generator",
        "reset_body": (
            "<p>Hello,</p>"
            "<p>Here is your reset code:<br><b style='font-size:18px'>{token}</b></p>"
            "<p>It is valid for a limited time. If you did not request this, ignore this email.</p>"
            "<p>— VPN Files Generator</p>"
        ),
    },
}


def _t(lang: str) -> dict:
    return _TEXTS.get((lang or "fr")[:2].lower(), _TEXTS["fr"])


def _api_key() -> str:
    return (settings.BREVO_API_KEY or "").strip()


def _from_email() -> str:
    return (settings.BREVO_FROM_EMAIL or "").strip()


def _from_name() -> str:
    return (settings.BREVO_FROM_NAME or "VPN Files Generator").strip()


def _send_sync(to_email: str, subject: str, html: str) -> None:
    key = _api_key()
    sender = _from_email()
    if not key:
        raise RuntimeError("BREVO_API_KEY manquant")
    if not sender:
        raise RuntimeError("BREVO_FROM_EMAIL manquant")

    payload = {
        "sender": {"name": _from_name(), "email": sender},
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        _BREVO_URL,
        data=data,
        method="POST",
        headers={
            "accept": "application/json",
            "content-type": "application/json",
            "api-key": key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            if status >= 300:
                body = resp.read().decode("utf-8", errors="replace")
                raise RuntimeError(f"Brevo a répondu {status}: {body[:300]}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        raise RuntimeError(f"Brevo HTTP {exc.code}: {body[:300]}") from exc


async def _send(to_email: str, subject: str, html: str) -> None:
    try:
        await asyncio.to_thread(_send_sync, to_email, subject, html)
    except Exception as exc:
        log.error("Echec envoi email à %s : %s", to_email, exc)


async def send_verification_code(email: str, code: str, language: str = "fr") -> None:
    t = _t(language)
    await _send(email, t["verify_subject"], t["verify_body"].format(code=code))


async def send_password_reset(email: str, token: str, language: str = "fr") -> None:
    t = _t(language)
    await _send(email, t["reset_subject"], t["reset_body"].format(token=token))
