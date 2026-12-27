from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterator

from .base import VPNProfile


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"JSON invalide: {path}") from exc


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def temp_workspace() -> Iterator[Path]:
    return TemporaryDirectory(prefix="vpnbot-codec-")


def profile_from_json(vpn_type: str, path: Path, metadata: dict[str, Any] | None = None) -> VPNProfile:
    return VPNProfile(vpn_type=vpn_type, values=read_json(path), metadata=metadata or {})
