from __future__ import annotations

import json
import random
import asyncio
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from sqlalchemy import case, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import SSHAccount, SSHProvisionAttempt


class SSHAccountError(RuntimeError):
    pass


class SSHAccountService:

    @property
    def fernet_key_preview(self) -> str:
        key = getattr(self.settings, 'ssh_db_key', '')
        if not key:
            return 'NON CONFIGURÉE'
        import hashlib
        return f"{key[:6]}...{key[-4:]} (sha256={hashlib.sha256(key.encode()).hexdigest()[:8]})"
    def __init__(self, settings: Settings) -> None:
        if not settings.ssh_db_key:
            raise SSHAccountError("SSH_DB_KEY est obligatoire pour stocker un compte SSH")
        try:
            self.cipher = Fernet(settings.ssh_db_key.encode())
        except Exception as exc:
            raise SSHAccountError("SSH_DB_KEY doit être une clé Fernet valide") from exc
        self.settings = settings
        self._provision_lock = asyncio.Lock()

    def targets(self) -> list[dict[str, str]]:
        path = self.settings.ssh_targets_file
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            data = json.loads(path.read_text("utf-8"))
            result = data["targets"]
        except (OSError, json.JSONDecodeError, KeyError) as exc:
            raise SSHAccountError(f"Liste SSH invalide ou introuvable: {path}") from exc
        if not result:
            raise SSHAccountError("La liste SSH ne contient aucune URL")
        return result

    def cycle_id(self, now: datetime | None = None) -> str:
        current = now or datetime.now(timezone.utc)
        zone = ZoneInfo(self.settings.ssh_timezone)
        local = current.astimezone(zone)
        anchor = datetime(1970, 1, 1, self.settings.ssh_renewal_hour, self.settings.ssh_renewal_minute, tzinfo=zone)
        epoch = int((local - anchor).total_seconds())
        cycle_seconds = self.settings.ssh_renewal_hours * 3600
        return str(epoch // cycle_seconds)

    def next_renewal_at(self, now: datetime | None = None) -> datetime:
        current = now or datetime.now(timezone.utc)
        zone = ZoneInfo(self.settings.ssh_timezone)
        local = current.astimezone(zone)
        candidate = local.replace(hour=self.settings.ssh_renewal_hour, minute=self.settings.ssh_renewal_minute, second=0, microsecond=0)
        if candidate < local:
            candidate += timedelta(hours=self.settings.ssh_renewal_hours)
        return candidate.astimezone(timezone.utc)

    async def latest(self, session: AsyncSession, provider: str = "vpneurope") -> SSHAccount | None:
        result = await session.execute(select(SSHAccount).where(SSHAccount.provider == provider, SSHAccount.is_active.is_(True)).order_by(desc(SSHAccount.created_at)).limit(1))
        return result.scalar_one_or_none()

    async def active_for_cycle(self, session: AsyncSession, cycle_id: str) -> SSHAccount | None:
        result = await session.execute(select(SSHAccount).where(SSHAccount.cycle_id == cycle_id, SSHAccount.is_active.is_(True)).order_by(SSHAccount.created_at).limit(1))
        return result.scalar_one_or_none()

    def needs_renewal(self, account: SSHAccount | None, now: datetime | None = None) -> bool:
        if account is None or account.is_active is False:
            return True
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        created = account.created_at.replace(tzinfo=timezone.utc) if account.created_at.tzinfo is None else account.created_at
        return current - created >= timedelta(hours=self.settings.ssh_account_lifetime_hours)

    async def get_or_create(self, session: AsyncSession, provider: str = "vpneurope") -> SSHAccount:
        current = await self.choose_for_generation(session, provider)
        if current:
            return current
        previous = await self.latest(session, provider)
        if previous and not self.needs_renewal(previous):
            return previous
        raise SSHAccountError("Aucun compte SSH disponible après les tentatives configurées")

    async def choose_for_generation(self, session: AsyncSession, provider: str = "vpneurope") -> SSHAccount | None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        region_priority = case(
            (SSHAccount.region == "europe", 1),
            (SSHAccount.region == "america", 2),
            (SSHAccount.region == "asia", 3),
            else_=4,
        )
        result = await session.execute(
            select(SSHAccount)
            .where(
                SSHAccount.provider == provider,
                SSHAccount.is_active.is_(True),
                (SSHAccount.expires_at.is_(None) | (SSHAccount.expires_at > now)),
            )
            .order_by(SSHAccount.use_count.asc(), desc(SSHAccount.created_at), region_priority.asc(), SSHAccount.id.asc())
            .limit(1)
        )
        return result.scalar_one_or_none()


    async def choose_random_any(self, session: AsyncSession) -> SSHAccount | None:
        """Compte SSH valide au hasard (tous providers / régions)."""
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        result = await session.execute(
            select(SSHAccount).where(
                SSHAccount.is_active.is_(True),
                (SSHAccount.expires_at.is_(None) | (SSHAccount.expires_at > now)),
            )
        )
        rows = list(result.scalars().all())
        return random.choice(rows) if rows else None

    async def get_or_create_for_tier(self, session: AsyncSession, *, premium: bool) -> SSHAccount:
        """Premium → provider vpneurope (Europe). Standard → tirage aléatoire."""
        if premium:
            return await self.get_or_create(session, provider="vpneurope")
        account = await self.choose_random_any(session)
        if account is not None:
            return account
        # repli : pool europe si rien d'autre
        return await self.get_or_create(session, provider="vpneurope")

    async def mark_used(self, session: AsyncSession, account: SSHAccount) -> None:
        account.use_count += 1
        account.last_used_at = datetime.utcnow()
        await session.flush()

    async def ensure_pool(self, session: AsyncSession, cycle_id: str | None = None) -> dict[str, int]:
        async with self._provision_lock:
            return await self._ensure_pool_unlocked(session, cycle_id)

    async def _ensure_pool_unlocked(self, session: AsyncSession, cycle_id: str | None = None) -> dict[str, int]:
        cycle = cycle_id or self.cycle_id()
        successes = 0
        failures = 0
        for target in self.targets():
            url = target["url"]
            for slot in range(1, self.settings.ssh_accounts_per_url + 1):
                attempt = await session.scalar(select(SSHProvisionAttempt).where(SSHProvisionAttempt.cycle_id == cycle, SSHProvisionAttempt.source_url == url, SSHProvisionAttempt.slot == slot))
                if attempt and attempt.status == "success":
                    successes += 1
                    continue
                if attempt and attempt.attempts >= self.settings.ssh_max_attempts_per_account:
                    failures += 1
                    continue
                if attempt is None:
                    attempt = SSHProvisionAttempt(cycle_id=cycle, source_url=url, country=target["country"], region=target["region"], slot=slot, attempts=0, status="failed")
                    session.add(attempt)
                    await session.flush()
                attempt.attempts += 1
                attempt.last_attempt_at = datetime.utcnow()
                try:
                    account_data = await asyncio.to_thread(self._run_creator, url)
                    account = SSHAccount(provider="vpneurope", country=target["country"], region=target["region"], source_url=url, cycle_id=cycle, host=account_data["host"], ssh_port=str(account_data.get("ssh_port", "22")), ssh_ssl_port=str(account_data.get("ssh_ssl_port", "443")), username=account_data["ssh_username"], password_encrypted=self.cipher.encrypt(account_data["ssh_password"].encode()).decode(), expires_at=self._expiry(account_data.get("expiry_timestamp")))
                    session.add(account)
                    await session.flush()
                    attempt.status = "success"
                    attempt.account_id = account.id
                    attempt.error_message = None
                    successes += 1
                except Exception as exc:
                    attempt.status = "failed"
                    attempt.error_message = str(exc)[-1000:]
                    failures += 1
                await session.flush()
        return {"cycle_id": cycle, "successes": successes, "failures": failures}

    def reveal_password(self, account: SSHAccount) -> str:
        return self.cipher.decrypt(account.password_encrypted.encode()).decode()

    def _expiry(self, timestamp: int | None) -> datetime | None:
        if not timestamp:
            return None
        return datetime.fromtimestamp(int(timestamp), tz=timezone.utc).replace(tzinfo=None)

    def _run_creator(self, source_url: str) -> dict[str, Any]:
        script = Path(self.settings.ssh_creator_script)
        if not script.is_absolute():
            script = Path.cwd() / script
        if not script.is_file():
            raise SSHAccountError(f"Utilitaire SSH introuvable: {script}")
        command = [sys.executable, str(script), "--mode", "auto", "--url", source_url]
        if self.settings.ssh_provider_password:
            command += ["--password", self.settings.ssh_provider_password]
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
        except subprocess.TimeoutExpired as exc:
            raise SSHAccountError(f"Timeout de création sur {source_url}") from exc
        if completed.returncode != 0:
            raise SSHAccountError(f"{source_url}: {(completed.stderr or completed.stdout or 'échec SSH').strip()[-900:]}")
        try:
            result = json.loads(completed.stdout)
            item = result[0]
            if not item.get("ok") or not item.get("admin_json"):
                raise ValueError(item.get("error", "création refusée"))
            return item["admin_json"]
        except Exception as exc:
            raise SSHAccountError(f"Réponse invalide pour {source_url}: {exc}") from exc


    async def diagnose(self, session: AsyncSession) -> dict[str, Any]:
        from sqlalchemy import desc, func, or_, select
        from app.db.models import SSHAccount
        from datetime import timezone
        now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
        total_accounts = await session.scalar(select(func.count(SSHAccount.id))) or 0
        active_accounts = await session.scalar(select(func.count(SSHAccount.id)).where(SSHAccount.is_active.is_(True))) or 0
        valid_accounts = await session.scalar(
            select(func.count(SSHAccount.id)).where(
                SSHAccount.is_active.is_(True),
                or_(SSHAccount.expires_at.is_(None), SSHAccount.expires_at > now_naive),
            )
        ) or 0
        
        test_decrypt = 'Aucun compte'
        decrypt_ok = False
        latest_acc = await session.scalar(select(SSHAccount).order_by(desc(SSHAccount.created_at)).limit(1))
        if latest_acc:
            try:
                self.reveal_password(latest_acc)
                test_decrypt = f'Succès sur #{latest_acc.id} ({latest_acc.host})'
                decrypt_ok = True
            except Exception as e:
                test_decrypt = f'ÉCHEC: {e}'
                decrypt_ok = False

        return {
            'total': total_accounts,
            'active': active_accounts,
            'valid': valid_accounts,
            'key_preview': self.fernet_key_preview,
            'decrypt_test': test_decrypt,
            'decrypt_ok': decrypt_ok,
            'latest_account': {
                'id': latest_acc.id,
                'host': latest_acc.host,
                'provider': latest_acc.provider,
                'expires_at': str(latest_acc.expires_at),
            } if latest_acc else None,
        }
