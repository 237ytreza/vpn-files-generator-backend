from __future__ import annotations

import random
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UdpAccount


class UdpAccountError(RuntimeError):
    pass


class UdpAccountService:
    """Sélection de comptes UDP Request (customudp.site → table udp_accounts)."""

    async def pick(self, session: AsyncSession) -> UdpAccount:
        today = date.today().isoformat()
        rows = list(
            (
                await session.scalars(
                    select(UdpAccount).where(
                        UdpAccount.is_active.is_(True),
                    )
                )
            ).all()
        )
        # Filtrer expirés (expiry YYYY-MM-DD)
        valid: list[UdpAccount] = []
        for acc in rows:
            exp = (acc.expiry or "").strip()
            if exp and exp < today:
                continue
            valid.append(acc)
        if not valid:
            raise UdpAccountError(
                "Aucun compte UDP actif en base. "
                "Lance scripts/get_udp_accounts.py pour synchroniser customudp.site."
            )
        # Préférer les moins utilisés
        valid.sort(key=lambda a: (a.use_count, random.random()))
        return valid[0]

    async def mark_used(self, session: AsyncSession, account: UdpAccount) -> None:
        account.use_count = int(account.use_count or 0) + 1
        account.last_used_at = datetime.utcnow()
        await session.flush()
