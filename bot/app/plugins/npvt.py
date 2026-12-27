from __future__ import annotations

from pathlib import Path

from .base import VPNProfile
from .external import ExternalCodec


class NpvtCodec(ExternalCodec):
    """NPV Tunnel (.npvt) — génération via NPVT_codec.py (white-box AES-CTR)."""

    vpn_type = "npvt"
    extension = ".npvt"
    display_name = "NPV Tunnel"

    def decrypt(self, source: Path) -> VPNProfile:
        raise NotImplementedError("Utiliser GeneratorService / NPVT_codec")

    def encrypt(self, profile: VPNProfile, destination: Path) -> Path:
        raise NotImplementedError("Utiliser GeneratorService / NPVT_codec")

    def load_template(self, source: Path) -> VPNProfile:
        return VPNProfile(self.vpn_type, {}, {"source": str(source)})
