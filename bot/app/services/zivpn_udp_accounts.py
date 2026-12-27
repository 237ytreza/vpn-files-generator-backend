from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ZivpnUdpAccount


class ZivpnUdpAccountError(RuntimeError):
    pass


class ZivpnUdpAccountService:
    """Sélection de comptes UDP ZIVPN (table zivpn_udp_accounts)."""

    async def pick(self, session: AsyncSession) -> ZivpnUdpAccount:
        result = await session.execute(
            select(ZivpnUdpAccount).where(ZivpnUdpAccount.is_active.is_(True))
        )
        rows = list(result.scalars().all())
        valid: list[ZivpnUdpAccount] = []
        today = datetime.utcnow().strftime("%Y-%m-%d")
        for row in rows:
            if row.expiry and row.expiry < today:
                continue
            valid.append(row)
        if not valid:
            raise ZivpnUdpAccountError(
                "Aucun compte UDP ZIVPN actif en base. "
                "Lance scripts/get_ziv_account.py pour synchroniser customudp.site."
            )
        valid.sort(key=lambda a: (a.use_count, a.last_used_at or datetime.min))
        return valid[0]

    async def mark_used(self, session: AsyncSession, account: ZivpnUdpAccount) -> None:
        account.use_count = int(account.use_count or 0) + 1
        account.last_used_at = datetime.utcnow()
        session.add(account)
        await session.commit()
