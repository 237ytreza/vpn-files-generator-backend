from __future__ import annotations

from pathlib import Path

from .base import VPNProfile
from .external import ExternalCodec


class HatCodec(ExternalCodec):
    """HA Tunnel (.hat) — generation via modifier-hat.py (boite noire)."""

    vpn_type = "hat"
    extension = ".hat"
    display_name = "HA Tunnel"

    def decrypt(self, source: Path) -> VPNProfile:
        raise NotImplementedError("Dechiffrement .hat non expose au bot")

    def encrypt(self, profile: VPNProfile, destination: Path) -> Path:
        raise NotImplementedError("Utiliser GeneratorService (modifier-hat.py)")

    def load_template(self, source: Path) -> VPNProfile:
        return VPNProfile(self.vpn_type, {}, {"source": str(source)})
