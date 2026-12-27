from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .base import VPNProfile
from .external import ExternalCodec, run_codec_script


class EHICodec(ExternalCodec):
    vpn_type = "ehi"
    extension = ".ehi"
    display_name = "HTTP Injector"

    def decrypt(self, source: Path) -> VPNProfile:
        source = source.resolve()
        with TemporaryDirectory(prefix="vpnbot-ehi-") as directory:
            work = Path(directory)
            input_path = work / "source.ehi"
            input_path.write_bytes(source.read_bytes())
            run_codec_script(self.script("http injector final/decrypt-ehi-final.py"), [str(input_path)], work)
            decoded_path = work / "source.json"
            bundle_path = work / "source.bundle.json"
            if not decoded_path.is_file() or not bundle_path.is_file():
                raise RuntimeError("EHI n’a pas produit le JSON et le bundle attendus")
            return VPNProfile(
                self.vpn_type,
                json.loads(decoded_path.read_text(encoding="utf-8")),
                {"source": str(source), "bundle": json.loads(bundle_path.read_text(encoding="utf-8"))},
            )

    def encrypt(self, profile: VPNProfile, destination: Path) -> Path:
        self.validate(profile)
        bundle = profile.metadata.get("bundle")
        if not isinstance(bundle, dict):
            raise ValueError("Profil EHI: bundle cryptographique manquant")
        if not isinstance(profile.values, dict):
            raise ValueError("Profil EHI: structure JSON attendue")
        destination = destination.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix="vpnbot-ehi-") as directory:
            work = Path(directory)
            json_path = work / "source.json"
            bundle_path = work / "source.bundle.json"
            json_path.write_text(json.dumps(profile.values, ensure_ascii=False, indent=2), encoding="utf-8")
            bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
            run_codec_script(self.script("http injector final/encrypt-final-ehi.py"), [str(json_path)], work)
            output = work / "source.reencrypted.ehi"
            if not output.is_file():
                raise RuntimeError("EHI n’a pas produit le fichier chiffré attendu")
            destination.write_bytes(output.read_bytes())
        return destination

    def load_template(self, source: Path) -> VPNProfile:
        return self.decrypt(source)
