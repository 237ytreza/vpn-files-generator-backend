from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .base import VPNProfile
from .external import ExternalCodec, run_codec_script


class DarkTunnelCodec(ExternalCodec):
    vpn_type = "darktunnel"
    extension = ".dark"
    display_name = "Dark Tunnel"

    def decrypt(self, source: Path) -> VPNProfile:
        source = source.resolve()
        with TemporaryDirectory(prefix="vpnbot-darktunnel-") as directory:
            work = Path(directory)
            (work / "test1.txt").write_bytes(source.read_bytes())
            run_codec_script(self.script("dark tunnel final/dechiffrer-darktunnel-final.py"), [], work)
            decoded = work / "test1_dechiffre.json"
            if not decoded.is_file():
                raise RuntimeError("Dark Tunnel n’a pas produit le JSON déchiffré attendu")
            return VPNProfile(self.vpn_type, json.loads(decoded.read_text(encoding="utf-8")), {"source": str(source)})

    def encrypt(self, profile: VPNProfile, destination: Path) -> Path:
        self.validate(profile)
        if not isinstance(profile.values, dict):
            raise ValueError("Profil Dark Tunnel: structure JSON attendue")
        destination = destination.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix="vpnbot-darktunnel-") as directory:
            work = Path(directory)
            (work / "test1_dechiffre.json").write_text(json.dumps(profile.values, ensure_ascii=False, indent=2), encoding="utf-8")
            run_codec_script(self.script("dark tunnel final/chiffrer-darktunnel-final.py"), [], work)
            output = work / "test1_reencrypte.txt"
            if not output.is_file():
                raise RuntimeError("Dark Tunnel n’a pas produit le fichier chiffré attendu")
            destination.write_bytes(output.read_bytes())
        return destination

    def load_template(self, source: Path) -> VPNProfile:
        return self.decrypt(source)
