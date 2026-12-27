from __future__ import annotations

from pathlib import Path

from .base import VPNProfile
from .external import ExternalCodec


class SocksIPCodec(ExternalCodec):
    """SocksIP Tunnel (.sip) — génération via json2sip.py --rebuild (boîte noire)."""

    vpn_type = "socksip"
    extension = ".sip"
    display_name = "SocksIP Tunnel"

    def decrypt(self, source: Path) -> VPNProfile:
        raise NotImplementedError("Déchiffrement .sip non exposé au bot")

    def encrypt(self, profile: VPNProfile, destination: Path) -> Path:
        raise NotImplementedError("Utiliser GeneratorService (json2sip.py --rebuild)")

    def load_template(self, source: Path) -> VPNProfile:
        return VPNProfile(self.vpn_type, {}, {"source": str(source)})
