from __future__ import annotations

from pathlib import Path

from .darktunnel import DarkTunnelCodec
from .ehi import EHICodec
from .hat import HatCodec
from .netmod import NetModCodec
from .socksip import SocksIPCodec
from .npvt import NpvtCodec
from .registry import CodecRegistry


def register_builtin_codecs(registry: CodecRegistry, root: Path) -> CodecRegistry:
    registry.register(EHICodec(root))
    registry.register(DarkTunnelCodec(root))
    registry.register(NetModCodec(root))
    registry.register(HatCodec(root))
    registry.register(SocksIPCodec(root))
    registry.register(NpvtCodec(root))
    return registry
