from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from tempfile import NamedTemporaryFile


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ensure_writable_dir(directory: Path) -> Path:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".write-probe"
        probe.write_bytes(b"")
        probe.unlink()
        return directory
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "vpn-files-generator" / "generated"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def atomic_replace(source: Path, destination: Path) -> Path:
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.replace(source, destination)
        return destination
    except OSError:
        # Fallback si destination.parent est en lecture seule (Vercel)
        fallback_dir = Path(tempfile.gettempdir()) / "vpn-files-generator" / "generated"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        fallback_dst = fallback_dir / destination.name
        os.replace(source, fallback_dst)
        return fallback_dst


def temporary_output(directory: Path, suffix: str) -> NamedTemporaryFile:
    target_dir = _ensure_writable_dir(directory)
    return NamedTemporaryFile(prefix=".vpnbot-", suffix=suffix, dir=target_dir, delete=False)
