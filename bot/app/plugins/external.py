from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from .base import VPNCodec


class CodecExecutionError(RuntimeError):
    """Raised when a protected codec CLI fails."""


class ExternalCodec(VPNCodec):
    """Codec basé sur des scripts externes (chiffrer/déchiffrer).

    Les sous-classes (EHI, NetMod, DarkTunnel) héritent de cette classe
    et appellent self.script("chemin/relatif.py").
    """

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def script(self, relative: str) -> Path:
        return self.root / relative

    # Méthodes abstraites de VPNCodec — les sous-classes les implémentent.
    def decrypt(self, source: Path):
        raise NotImplementedError

    def encrypt(self, profile, destination: Path):
        raise NotImplementedError

    def load_template(self, source: Path):
        raise NotImplementedError


def codec_environment() -> dict[str, str]:
    """Environnement pour les sous-processus : garantit que les paquets
    installés (Crypto, msgpack, ...) sont importables par les scripts codecs,
    y compris sur Vercel où site-packages n'est pas toujours hérité."""
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    paths = [p for p in sys.path if p]
    parts = [existing] if existing else []
    parts.extend(paths)
    env["PYTHONPATH"] = ":".join(parts)
    return env


def run_codec_script(script: Path, args: list[str], cwd: Path) -> str:
    """Exécute un script codec et retourne stdout+stderr combinés (pour logs admin).

    Lève CodecExecutionError si le code de retour est non nul.
    """
    if not script.is_file():
        raise CodecExecutionError(f"Script codec introuvable: {script}")
    command = [sys.executable, str(script), *args]
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
            env=codec_environment(),
        )
    except subprocess.TimeoutExpired as exc:
        raise CodecExecutionError(
            f"Codec interrompu après dépassement du délai: {script.name}"
        ) from exc

    combined = "\n".join(
        part for part in (completed.stdout or "", completed.stderr or "") if part.strip()
    ).strip()

    if completed.returncode != 0:
        detail = combined or "aucun détail"
        raise CodecExecutionError(
            f"Échec du codec {script.name} (code {completed.returncode}): {detail[-1000:]}"
        )
    return combined
