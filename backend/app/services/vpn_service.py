"""Catalogue des formats, pays et réseaux exposés à l'app/site.

Les ids correspondent exactement aux branches de GeneratorEngine.generate().
Formats alignés bot : + Orange2, NPVT, EHI.
"""
from typing import List
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.api.schemas import VPNType, Country, Network
from app.db.models_api import SSHAccount

VPN_TYPES = {
    "darktunnel": {"display_name": "Dark Tunnel", "file_extension": ".dark",
                   "description": "Configuration Dark Tunnel", "requires_premium_plus": False},
    "hat": {"display_name": "HA Tunnel", "file_extension": ".hat",
            "description": "Configuration HA Tunnel Plus", "requires_premium_plus": False},
    "socksip": {"display_name": "SocksIP", "file_extension": ".sip",
                "description": "Configuration SocksIP (SSH ou UDP)", "requires_premium_plus": False},
    "zivpn": {"display_name": "ZIVPN", "file_extension": ".ziv",
              "description": "Configuration ZIVPN", "requires_premium_plus": True},
    "netmod": {"display_name": "NetMod", "file_extension": ".nm",
               "description": "Configuration NetMod", "requires_premium_plus": False},
    "orange": {"display_name": "Orange illimité (classique)", "file_extension": ".dark",
               "description": "Fichier Orange historique (quota hebdomadaire)", "requires_premium_plus": False},
    "orange2": {"display_name": "Orange 2 (pool serveurs)", "file_extension": ".nm",
                "description": "Orange 2 : NetMod / Dark Tunnel / NPVT selon le serveur", "requires_premium_plus": False},
    "npvt": {"display_name": "NPV Tunnel", "file_extension": ".npvt",
             "description": "Configuration NPV Tunnel", "requires_premium_plus": False},
    "ehi": {"display_name": "HTTP Injector (EHI)", "file_extension": ".ehi",
            "description": "Profil HTTP Injector", "requires_premium_plus": False},
}

COUNTRIES = ["Cameroun", "RDC", "Cote d'Ivoire", "Senegal"]

NETWORKS_BY_COUNTRY = {
    "cameroun": ["MTN", "Orange", "Camtel"],
    "rdc": ["Vodacom", "Airtel", "Orange", "Africell"],
    "cote d'ivoire": ["MTN", "Orange", "Moov"],
    "senegal": ["Orange", "Free", "Expresso"],
}


def get_vpn_types(is_premium_plus: bool = False) -> List[VPNType]:
    types = []
    for type_id, cfg in VPN_TYPES.items():
        if cfg["requires_premium_plus"] and not is_premium_plus:
            continue
        types.append(VPNType(id=type_id, **cfg))
    return types


def get_countries(db: Session) -> List[Country]:
    counts = {}
    try:
        rows = (db.query(SSHAccount.country, func.count(SSHAccount.id))
                  .filter(SSHAccount.is_active == True)  # noqa: E712
                  .group_by(SSHAccount.country).all())
        counts = {(c or "").strip().lower(): n for c, n in rows}
    except Exception:
        counts = {}
    return [Country(name=c, available_accounts=int(counts.get(c.lower(), 0))) for c in COUNTRIES]


def get_networks(country: str) -> List[Network]:
    nets = NETWORKS_BY_COUNTRY.get((country or "").strip().lower(), ["MTN", "Orange"])
    return [Network(name=n) for n in nets]
