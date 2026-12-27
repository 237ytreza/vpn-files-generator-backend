from __future__ import annotations

import random
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    DevAccount,
    DevChatLink,
    DevConfigMessage,
    DevPayload,
    DevSni,
    DevSshAccount,
    PremiumAccount,
    PremiumPlusAccount,
)
from app.services.bot_settings import get_setting, set_setting

COUNTRY_ABBR = {
    "Cameroun": "CM",
    "Côte d'Ivoire": "CI",
    "Cote d'Ivoire": "CI",
    "Congo": "CG",
    "RDC": "CD",
    "Sénégal": "SN",
    "Senegal": "SN",
    "Mali": "ML",
    "Burkina Faso": "BF",
    "Gabon": "GA",
    "Nigeria": "NG",
    "Tunisie": "TN",
    "Royaume-Uni": "GB",
    "International": "INT",
    "Inconnu": "XX",
}

SSH_RE = re.compile(r"^([^:@\s]+):(\d+)@([^:]+):(.+)$")


def parse_date_dmy(value: str) -> datetime:
    value = value.strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError(f"Date invalide: {value!r} (JJ/MM/AAAA ou JJ/MM/AAAA HH:MM)")


def parse_ssh_line(line: str) -> tuple[str, str, str, str]:
    match = SSH_RE.match(line.strip())
    if not match:
        raise ValueError("Format SSH invalide. Attendu : ip:port@username:password")
    return match.group(1), match.group(2), match.group(3), match.group(4)


def country_abbr(pays: str) -> str:
    if pays in COUNTRY_ABBR:
        return COUNTRY_ABBR[pays]
    letters = "".join(c for c in pays.upper() if c.isascii() and c.isalpha())
    return (letters[:3] or "XX")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AccountService:
    async def is_premium(self, session: AsyncSession, telegram_id: int) -> PremiumAccount | None:
        row = await session.scalar(select(PremiumAccount).where(PremiumAccount.telegram_id == telegram_id))
        if row is None or row.expires_at <= utcnow():
            return None
        return row

    async def is_dev(self, session: AsyncSession, telegram_id: int) -> DevAccount | None:
        return await session.scalar(select(DevAccount).where(DevAccount.telegram_id == telegram_id))

    async def is_premium_plus(self, session: AsyncSession, telegram_id: int) -> PremiumPlusAccount | None:
        row = await session.scalar(
            select(PremiumPlusAccount).where(PremiumPlusAccount.telegram_id == telegram_id)
        )
        if row is None or row.expires_at <= utcnow():
            return None
        return row

    async def add_premium_plus(
        self, session: AsyncSession, telegram_id: int, expires_at: datetime, created_by: int
    ) -> PremiumPlusAccount:
        row = await session.scalar(
            select(PremiumPlusAccount).where(PremiumPlusAccount.telegram_id == telegram_id)
        )
        if row is None:
            row = PremiumPlusAccount(
                telegram_id=telegram_id, expires_at=expires_at, created_by=created_by
            )
            session.add(row)
        else:
            row.expires_at = expires_at
            row.created_by = created_by
        await session.flush()
        return row

    async def del_premium_plus(self, session: AsyncSession, telegram_id: int) -> bool:
        row = await session.scalar(
            select(PremiumPlusAccount).where(PremiumPlusAccount.telegram_id == telegram_id)
        )
        if row is None:
            return False
        await session.delete(row)
        await session.flush()
        return True

    async def add_premium(self, session: AsyncSession, telegram_id: int, expires_at: datetime, created_by: int) -> PremiumAccount:
        row = await session.scalar(select(PremiumAccount).where(PremiumAccount.telegram_id == telegram_id))
        if row is None:
            row = PremiumAccount(telegram_id=telegram_id, expires_at=expires_at, created_by=created_by)
            session.add(row)
        else:
            row.expires_at = expires_at
            row.alert_sent_at = None
            row.created_by = created_by
        await session.flush()
        return row

    async def extend_premium(
        self, session: AsyncSession, telegram_id: int, days: int, created_by: int = 0
    ) -> PremiumAccount:
        """Ajoute des jours Premium à partir de max(now, expires_at actuel)."""
        if days <= 0:
            row = await session.scalar(select(PremiumAccount).where(PremiumAccount.telegram_id == telegram_id))
            if row is None:
                row = PremiumAccount(telegram_id=telegram_id, expires_at=utcnow(), created_by=created_by)
                session.add(row)
                await session.flush()
            return row
        now = utcnow()
        row = await session.scalar(select(PremiumAccount).where(PremiumAccount.telegram_id == telegram_id))
        if row is None or row.expires_at <= now:
            new_exp = now + timedelta(days=days)
            if row is None:
                row = PremiumAccount(telegram_id=telegram_id, expires_at=new_exp, created_by=created_by)
                session.add(row)
            else:
                row.expires_at = new_exp
                row.alert_sent_at = None
        else:
            row.expires_at = row.expires_at + timedelta(days=days)
            row.alert_sent_at = None
        await session.flush()
        return row

    async def del_premium(self, session: AsyncSession, telegram_id: int) -> bool:
        row = await session.scalar(select(PremiumAccount).where(PremiumAccount.telegram_id == telegram_id))
        if row is None:
            return False
        await session.delete(row)
        return True

    async def add_dev(self, session: AsyncSession, telegram_id: int, created_by: int) -> DevAccount:
        row = await session.scalar(select(DevAccount).where(DevAccount.telegram_id == telegram_id))
        if row is None:
            row = DevAccount(telegram_id=telegram_id, created_by=created_by)
            session.add(row)
            await session.flush()
        return row

    async def del_dev(self, session: AsyncSession, telegram_id: int) -> bool:
        row = await session.scalar(select(DevAccount).where(DevAccount.telegram_id == telegram_id))
        if row is None:
            return False
        for model in (DevChatLink, DevPayload, DevSni, DevConfigMessage, DevSshAccount):
            items = (await session.execute(select(model).where(model.telegram_id == telegram_id))).scalars().all()
            for item in items:
                await session.delete(item)
        await session.delete(row)
        return True

    async def link_chat(self, session: AsyncSession, telegram_id: int, chat_id: int) -> DevChatLink:
        existing = await session.scalar(
            select(DevChatLink).where(DevChatLink.telegram_id == telegram_id, DevChatLink.chat_id == chat_id)
        )
        if existing:
            return existing
        link = DevChatLink(telegram_id=telegram_id, chat_id=chat_id)
        session.add(link)
        await session.flush()
        return link

    async def unlink_chat(self, session: AsyncSession, telegram_id: int, chat_id: int) -> bool:
        row = await session.scalar(
            select(DevChatLink).where(DevChatLink.telegram_id == telegram_id, DevChatLink.chat_id == chat_id)
        )
        if row is None:
            return False
        await session.delete(row)
        return True

    async def list_chats(self, session: AsyncSession, telegram_id: int) -> list[int]:
        rows = (await session.execute(select(DevChatLink.chat_id).where(DevChatLink.telegram_id == telegram_id))).all()
        return [r[0] for r in rows]

    async def valid_dev_ssh(self, session: AsyncSession, telegram_id: int) -> list[DevSshAccount]:
        now = utcnow()
        rows = (await session.execute(select(DevSshAccount).where(DevSshAccount.telegram_id == telegram_id))).scalars().all()
        return [r for r in rows if r.expires_at is None or r.expires_at > now]

    async def pick_dev_ssh(self, session: AsyncSession, telegram_id: int) -> DevSshAccount | None:
        rows = await self.valid_dev_ssh(session, telegram_id)
        return random.choice(rows) if rows else None

    async def list_dev_payloads(self, session: AsyncSession, telegram_id: int, pays: str | None = None, reseau: str | None = None) -> list[DevPayload]:
        q = select(DevPayload).where(DevPayload.telegram_id == telegram_id)
        if pays:
            q = q.where(DevPayload.pays == pays)
        if reseau:
            q = q.where(DevPayload.reseau == reseau)
        return list((await session.execute(q)).scalars().all())

    async def pick_dev_payload(self, session: AsyncSession, telegram_id: int, pays: str, reseau: str, premium: bool) -> DevPayload | None:
        rows = await self.list_dev_payloads(session, telegram_id, pays, reseau)
        if not rows:
            return None
        if premium:
            eligible = [r for r in rows if r.quantite_mo == 0 or r.quantite_mo >= 200]
            pool = eligible or rows
        else:
            pool = rows
        return random.choice(pool)

    async def pick_dev_sni(self, session: AsyncSession, telegram_id: int, pays: str, reseau: str) -> DevSni | None:
        rows = list((await session.execute(
            select(DevSni).where(DevSni.telegram_id == telegram_id, DevSni.pays == pays, DevSni.reseau == reseau)
        )).scalars().all())
        if not rows:
            rows = list((await session.execute(
                select(DevSni).where(DevSni.telegram_id == telegram_id, DevSni.pays == pays)
            )).scalars().all())
        return random.choice(rows) if rows else None

    async def pick_dev_message(self, session: AsyncSession, telegram_id: int) -> DevConfigMessage | None:
        rows = list((await session.execute(
            select(DevConfigMessage).where(DevConfigMessage.telegram_id == telegram_id)
        )).scalars().all())
        return random.choice(rows) if rows else None

    async def set_alert_days(self, session: AsyncSession, days: int) -> None:
        await set_setting(session, "premium_alert_days", str(max(0, days)))

    async def alert_days(self, session: AsyncSession) -> int:
        raw = await get_setting(session, "premium_alert_days")
        try:
            return max(0, int(raw or "3"))
        except ValueError:
            return 3

    async def process_premium_alerts(self, session: AsyncSession) -> list[tuple[int, str]]:
        days = await self.alert_days(session)
        now = utcnow()
        rows = list((await session.execute(select(PremiumAccount))).scalars().all())
        events: list[tuple[int, str]] = []
        for row in rows:
            if row.expires_at <= now:
                events.append((row.telegram_id, "expired"))
                await session.delete(row)
                continue
            if days > 0 and (row.expires_at - now) <= timedelta(days=days) and row.alert_sent_at is None:
                row.alert_sent_at = now
                events.append((row.telegram_id, "warn"))
        return events
