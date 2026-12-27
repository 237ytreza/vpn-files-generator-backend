from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class GenerationFields:
    payload: str = ""
    sni: str = ""
    message: str = ""
    expiry_timestamp: int = 0
    ssh_host: str = ""
    ssh_port: str = "22"
    ssh_ssl_port: str = "443"
    ssh_username: str = ""
    ssh_password: str = ""
    ssh_remark: str = ""
    socksip_mode: str = ""
    zivpn_mode: str = ""
    expire_file_ms: int = 0

    @classmethod
    def from_ssh_account(cls, account: dict[str, Any], **kwargs: Any) -> "GenerationFields":
        return cls(
            ssh_host=str(account.get("host", "")),
            ssh_port=str(account.get("ssh_port", "22")),
            ssh_ssl_port=str(account.get("ssh_ssl_port", account.get("ssh_port", "443"))),
            ssh_username=str(account.get("ssh_username", "")),
            ssh_password=str(account.get("ssh_password", "")),
            **kwargs,
        )
