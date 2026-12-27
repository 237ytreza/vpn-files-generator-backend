from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class VPNProfile:
    vpn_type: str
    values: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


class VPNCodec(ABC):
    vpn_type: str
    extension: str
    display_name: str

    @abstractmethod
    def decrypt(self, source: Path) -> VPNProfile:
        raise NotImplementedError

    @abstractmethod
    def encrypt(self, profile: VPNProfile, destination: Path) -> Path:
        raise NotImplementedError

    @abstractmethod
    def load_template(self, source: Path) -> VPNProfile:
        raise NotImplementedError

    def validate(self, profile: VPNProfile) -> None:
        if profile.vpn_type != self.vpn_type:
            raise ValueError(f"Profil {profile.vpn_type!r} incompatible avec {self.vpn_type!r}")
