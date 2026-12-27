"""Accès base Orange 2. Pas de commit ici : l'appelant maîtrise les transactions.

Cycle d'une livraison : reserve() + commit → génération + envoi → confirm() ou release()/mark_uncertain().
Rien n'est débité à l'affichage du menu ni au choix de l'application.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.orange2_models import Orange2Account, Orange2Delivery
from app.services import orange2_core as core
from app.services import orange2_policy as policy

LOCK_NAMESPACE = 7802403


def naive_utc(value: datetime) -> datetime:
    return policy.utc(value).replace(tzinfo=None)


def view(account: Orange2Account) -> core.AccountView:
    return core.AccountView(account.id, account.domain, account.expires_at, account.verified_at is not None)


async def lock_user(session: AsyncSession, telegram_id: int) -> None:
    """Verrou transactionnel par utilisateur (PostgreSQL) : vérification + réservation sérialisées."""
    if session.get_bind().dialect.name == 'postgresql':
        await session.execute(text('SELECT pg_advisory_xact_lock(:ns, hashtext(:key))'),
                              {'ns': LOCK_NAMESPACE, 'key': str(telegram_id)})


async def active_accounts(session: AsyncSession) -> list[Orange2Account]:
    rows = await session.scalars(select(Orange2Account).where(Orange2Account.is_active.is_(True)))
    return list(rows.all())


async def sweep_stale(session: AsyncSession, telegram_id: int, now: datetime) -> int:
    """Une réservation jamais conclue (arrêt de la fonction, timeout) devient 'uncertain' :
    le fichier a peut-être été envoyé, on ne la rembourse pas à l'aveugle (voir /orange2_release)."""
    limit = naive_utc(now) - core.STALE_RESERVATION
    result = await session.execute(
        update(Orange2Delivery)
        .where(Orange2Delivery.telegram_id == telegram_id, Orange2Delivery.status == core.RESERVED,
               Orange2Delivery.reserved_at < limit)
        .values(status=core.UNCERTAIN, error='réservation périmée (timeout)'))
    return int(result.rowcount or 0)


async def counted_events(session: AsyncSession, telegram_id: int, now: datetime, window_hours: int) -> list[datetime]:
    start = naive_utc(now) - timedelta(hours=window_hours)
    rows = await session.execute(
        select(Orange2Delivery.reserved_at)
        .where(Orange2Delivery.telegram_id == telegram_id, Orange2Delivery.reserved_at > start,
               Orange2Delivery.status.in_((core.RESERVED, *core.COUNTED_STATUSES))))
    return [row[0] for row in rows.all()]


async def has_inflight(session: AsyncSession, telegram_id: int, now: datetime) -> bool:
    limit = naive_utc(now) - core.STALE_RESERVATION
    found = await session.scalar(
        select(Orange2Delivery.id)
        .where(Orange2Delivery.telegram_id == telegram_id, Orange2Delivery.status == core.RESERVED,
               Orange2Delivery.reserved_at >= limit).limit(1))
    return found is not None


async def status_for_menu(session: AsyncSession, telegram_id: int, plan: str, now: datetime, values: dict):
    """Lecture seule (aucun débit) : état du quota pour le menu."""
    events = await counted_events(session, telegram_id, now, int(values['quota_window_hours']))
    return policy.quota_status(core.normalize_plan(plan), events, now, values)


@dataclass
class Reservation:
    decision: core.Decision
    delivery_id: int | None = None
    account: Orange2Account | None = None
    used_after: int = 0


async def reserve(session: AsyncSession, *, telegram_id: int, plan: str, app: str, account_id: int,
                  request_key: str, values: dict, now: datetime) -> Reservation:
    """Étape 1 : décider puis inscrire la réservation. L'appelant fait commit() avant de générer."""
    await lock_user(session, telegram_id)
    duplicate = await session.scalar(
        select(Orange2Delivery.id).where(Orange2Delivery.request_key == request_key)) is not None
    await sweep_stale(session, telegram_id, now)
    accounts = await active_accounts(session)
    events = await counted_events(session, telegram_id, now, int(values['quota_window_hours']))
    decision = core.decide(
        plan=plan, app=app, account_id=account_id, accounts=[view(a) for a in accounts],
        counted_events=events,
        has_inflight=await has_inflight(session, telegram_id, now), duplicate=duplicate, now=now, values=values)
    if decision.kind != 'ok':
        return Reservation(decision)
    delivery = Orange2Delivery(
        telegram_id=telegram_id, account_id=account_id, vpn_type=core.APP_TO_VPN[app],
        plan=core.normalize_plan(plan), status=core.RESERVED, request_key=request_key,
        reserved_at=naive_utc(now), file_expires_at=naive_utc(decision.file_expiry))
    session.add(delivery)
    await session.flush()
    account = next(a for a in accounts if a.id == account_id)
    return Reservation(decision, delivery.id, account, used_after=len(events) + 1)


async def _finish(session: AsyncSession, delivery_id: int, allowed: tuple[str, ...], **values) -> bool:
    result = await session.execute(
        update(Orange2Delivery).where(Orange2Delivery.id == delivery_id, Orange2Delivery.status.in_(allowed))
        .values(**values))
    return bool(result.rowcount)


async def confirm(session: AsyncSession, delivery_id: int, now: datetime) -> bool:
    return await _finish(session, delivery_id, (core.RESERVED, core.UNCERTAIN),
                         status=core.CONFIRMED, confirmed_at=naive_utc(now), error=None)


async def release(session: AsyncSession, delivery_id: int, error: str) -> bool:
    """Échec certain (génération ou refus Telegram) : le quota n'est pas consommé."""
    return await _finish(session, delivery_id, (core.RESERVED,), status=core.RELEASED, error=error[:500])


async def mark_uncertain(session: AsyncSession, delivery_id: int, error: str) -> bool:
    """Réseau/timeout à l'envoi : le fichier a pu partir. Compté, remboursable par l'admin."""
    return await _finish(session, delivery_id, (core.RESERVED,), status=core.UNCERTAIN, error=error[:500])


async def admin_release(session: AsyncSession, delivery_id: int) -> bool:
    return await _finish(session, delivery_id, (core.UNCERTAIN,), status=core.RELEASED, error='remboursé par un admin')
