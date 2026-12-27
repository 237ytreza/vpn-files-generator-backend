"""Génération des fichiers Orange 2 : exactement la chaîne utilisée pour MTN SSH Cameroun.

GeneratorService.generate(vpn, template, GenerationFields, filename) → map des champs → codec existant.
Seuls changent : le modèle (dossier « orange2 final/ »), le payload, le compte SSH et l'expiration.
Les codecs protégés ne sont ni modifiés ni réimplémentés.
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

from app.services import orange2_core as core
from app.services.fields import GenerationFields

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TEMPLATES = {
    core.APP_NETMOD: 'orange2 final/template-netmod.json',
    core.APP_DARKTUNNEL: 'orange2 final/template-darktunnel.json',
    core.APP_NPVT: 'orange2 final/template-npvt.npvt',
}
ENV_OVERRIDES = {
    core.APP_NETMOD: 'ORANGE2_NETMOD_TEMPLATE',
    core.APP_DARKTUNNEL: 'ORANGE2_DARKTUNNEL_TEMPLATE',
    core.APP_NPVT: 'ORANGE2_NPVT_TEMPLATE',
}


class Orange2TemplateMissing(RuntimeError):
    pass


def template_path(app: str) -> Path:
    raw = os.environ.get(ENV_OVERRIDES[app]) or DEFAULT_TEMPLATES[app]
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


def template_available(app: str) -> bool:
    return template_path(app).is_file()


async def generate_file(generator, app: str, fields: dict, filename: str):
    """Appelle le générateur existant hors de la boucle d'événements (les codecs sont des sous-processus)."""
    template = template_path(app)
    if not template.is_file():
        raise Orange2TemplateMissing(f'Modèle Orange 2 introuvable : {template.name}')
    return await asyncio.to_thread(
        generator.generate, core.APP_TO_VPN[app], template, GenerationFields(**fields), filename)
