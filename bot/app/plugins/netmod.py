from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from .base import VPNProfile
from .external import ExternalCodec, run_codec_script


class NetModCodec(ExternalCodec):
    vpn_type = "netmod"
    extension = ".nm"
    display_name = "NetMod"

    def decrypt(self, source: Path) -> VPNProfile:
        source = source.resolve()
        with TemporaryDirectory(prefix="vpnbot-netmod-") as directory:
            work = Path(directory)
            output = work / "decoded.txt"
            run_codec_script(self.script("netmod final/dechiffrer-netmod.py"), [str(source), str(output)], work)
            return VPNProfile(self.vpn_type, {"plaintext": output.read_text(encoding="utf-8")}, {"source": str(source)})

    def encrypt(self, profile: VPNProfile, destination: Path) -> Path:
        self.validate(profile)
        plaintext = profile.values.get("plaintext")
        if not isinstance(plaintext, str) or not plaintext:
            raise ValueError("Profil NetMod: plaintext manquant")
        destination = destination.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix="vpnbot-netmod-") as directory:
            work = Path(directory)
            source = work / "decoded.txt"
            output = work / "generated.nm"
            source.write_text(plaintext, encoding="utf-8")
            run_codec_script(self.script("netmod final/chiffrer-netmod.py"), [str(source), str(output)], work)
            destination.write_bytes(output.read_bytes())
        return destination

    def load_template(self, source: Path) -> VPNProfile:
        return self.decrypt(source)
