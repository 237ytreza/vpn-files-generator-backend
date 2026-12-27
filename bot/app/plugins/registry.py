from __future__ import annotations

from .base import VPNCodec


class CodecRegistry:
    def __init__(self) -> None:
        self._codecs: dict[str, VPNCodec] = {}

    def register(self, codec: VPNCodec) -> None:
        key = codec.vpn_type.strip().lower()
        if not key:
            raise ValueError("vpn_type ne peut pas être vide")
        if key in self._codecs:
            raise ValueError(f"Codec déjà enregistré: {key}")
        self._codecs[key] = codec

    def get(self, vpn_type: str) -> VPNCodec:
        try:
            return self._codecs[vpn_type.strip().lower()]
        except KeyError as exc:
            raise KeyError(f"Codec VPN inconnu: {vpn_type}") from exc

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._codecs))


registry = CodecRegistry()
