from __future__ import annotations

import os
import tempfile
from pathlib import Path

from app.bot.runtime import build_application
from app.core.config import settings
from app.db.session import session_factory
from app.plugins.builtin import register_builtin_codecs
from app.plugins.registry import CodecRegistry
from app.services.generator import GeneratorService
from app.services.params import ParamsService
from app.services.quota import QuotaService
from app.services.ssh_accounts import SSHAccountService
from app.services.scheduler import SchedulerService


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def resolve(path: Path) -> Path:
    return path if path.is_absolute() else project_root() / path


def writable_dir(preferred: Path, fallback_name: str) -> Path:
    """Retourne un répertoire inscriptible.

    Sur Vercel (AWS Lambda), /var/task est en lecture seule : on bascule
    automatiquement vers /tmp, seul emplacement inscriptible.
    """
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".write-probe"
        probe.write_bytes(b"")
        probe.unlink()
        return preferred
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "vpn-files-generator" / fallback_name
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def build_services() -> dict:
    root = project_root()
    registry = register_builtin_codecs(CodecRegistry(), root)
    templates = {
        "ehi": resolve(settings.ehi_template_path),
        "darktunnel": resolve(settings.darktunnel_template_path),
        "netmod": resolve(settings.netmod_template_path),
        "hat": resolve(settings.hat_templates_dir),
        # SocksIP : le générateur choisit ssh/udp selon pays/réseau
        "socksip": resolve(settings.socksip_ssh_template_path),
        "socksip_ssh": resolve(settings.socksip_ssh_template_path),
        "socksip_udp": resolve(settings.socksip_udp_template_path),
        "zivpn": resolve(settings.zivpn_template_path),
        "npvt": resolve(settings.npvt_template_path),
    }
    services = {
        "settings": settings,
        "session_factory": session_factory,
        "quota": QuotaService(settings.default_daily_quota),
        "params": ParamsService(resolve(settings.params_dir)),
        "generator": GeneratorService(
            registry,
            writable_dir(resolve(settings.output_dir), "generated"),
            project_root=root,
        ),
        "ssh_service": SSHAccountService(settings),
        "templates": templates,
    }
    services["scheduler"] = SchedulerService(session_factory, services)
    return services


def build_telegram_application():
    return build_application(settings.telegram_bot_token, build_services())


def render_port() -> int:
    return int(os.getenv("PORT", "10000"))
