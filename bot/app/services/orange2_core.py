"""Orange 2 : logique pure (aucun accès base, Telegram ni codec).

Tout ce qui décide (pool, quota, expiration, réservation, champs injectés) est ici
pour être testable sans environnement. Les modules orange2_store / orange2_flow
ne font que lire/écrire et envoyer.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable, Sequence

from app.services import orange2_policy as policy

APP_NETMOD = 'nm'
APP_DARKTUNNEL = 'dt'
APP_NPVT = 'np'
APPS = (APP_NETMOD, APP_DARKTUNNEL, APP_NPVT)
APP_TO_VPN = {APP_NETMOD: 'netmod', APP_DARKTUNNEL: 'darktunnel', APP_NPVT: 'npvt'}
APP_NAMES = {APP_NETMOD: 'NetMod', APP_DARKTUNNEL: 'Dark Tunnel', APP_NPVT: 'NPV Tunnel'}
PUBLIC_FILENAMES = {
    APP_NETMOD: 'ORANGE_ILLIMITE.nm',
    APP_DARKTUNNEL: 'ORANGE_ILLIMITE.dark',
    APP_NPVT: 'ORANGE_ILLIMITE.npvt',
}

# Statuts d'une livraison (table orange2_deliveries).
RESERVED, CONFIRMED, RELEASED, UNCERTAIN = 'reserved', 'confirmed', 'released', 'uncertain'
COUNTED_STATUSES = (CONFIRMED, UNCERTAIN)        # + RESERVED tant qu'elle n'est pas périmée
STALE_RESERVATION = timedelta(seconds=180)


def normalize_plan(plan: str) -> str:
    """orange_quota.resolve_plan renvoie aussi 'exempt' (admin) : traité comme Premium Plus."""
    if plan == 'exempt':
        return 'premiumplus'
    if plan not in ('free', 'premium', 'premiumplus'):
        raise ValueError('Formule inconnue.')
    return plan


@dataclass(frozen=True)
class AccountView:
    """Vue sans secret d'un compte Orange 2."""
    id: int
    domain: str
    expires_at: datetime
    verified: bool = False


def usable(accounts: Iterable[AccountView], now: datetime, min_minutes: int) -> list[AccountView]:
    limit = policy.utc(now) + timedelta(minutes=min_minutes)
    return sorted((a for a in accounts if policy.utc(a.expires_at) > limit),
                  key=lambda a: (-policy.utc(a.expires_at).timestamp(), a.id))


def assign_pools(accounts: Sequence[AccountView], now: datetime, values: dict) -> dict[int, str]:
    """Les comptes à la plus longue durée restante forment le pool premium (pourcentage arrondi vers le haut)."""
    ranked = usable(accounts, now, int(values['min_serve_minutes']))
    count = policy.reserved_count(len(ranked), int(values['premium_pool_pct']))
    return {a.id: ('premium' if i < count else 'standard') for i, a in enumerate(ranked)}


def visible_accounts(plan: str, accounts: Sequence[AccountView], now: datetime, values: dict) -> list[AccountView]:
    plan = normalize_plan(plan)
    pools = assign_pools(accounts, now, values)
    return [a for a in usable(accounts, now, int(values['min_serve_minutes']))
            if policy.pool_allowed(plan, pools[a.id])]


def format_duration(delta: timedelta) -> str:
    minutes = max(0, int(delta.total_seconds() // 60))
    if minutes < 60:
        return f'{minutes} min'
    hours, rest = divmod(minutes, 60)
    return f'{hours} h {rest:02d}' if rest else f'{hours} h'


def server_label(prefix: str, account: AccountView, plan: str, now: datetime, values: dict) -> str:
    """Ex. « Srv-12 · 24 h » : durée réellement offerte pour cette formule, aucun protocole."""
    expiry = policy.file_expiry(normalize_plan(plan), now, account.expires_at, values)
    return f'{prefix}{account.id} · {format_duration(expiry - policy.utc(now))}'


@dataclass(frozen=True)
class Decision:
    kind: str                     # ok | duplicate | busy | quota | unavailable
    file_expiry: datetime | None = None
    retry_at: datetime | None = None


def decide(*, plan: str, app: str, account_id: int, accounts: Sequence[AccountView],
           counted_events: Sequence[datetime], has_inflight: bool, duplicate: bool,
           now: datetime, values: dict) -> Decision:
    """Ordre : doublon → génération en cours → quota → disponibilité du compte."""
    plan = normalize_plan(plan)
    if duplicate:
        return Decision('duplicate')
    if has_inflight:
        return Decision('busy')
    quota = policy.quota_status(plan, counted_events, now, values)
    if not quota.allowed:
        return Decision('quota', retry_at=quota.retry_at)
    if app == APP_DARKTUNNEL and values['darktunnel_enabled'] != '1':
        return Decision('unavailable')
    chosen = next((a for a in visible_accounts(plan, accounts, now, values) if a.id == account_id), None)
    if chosen is None:
        return Decision('unavailable')
    return Decision('ok', file_expiry=policy.file_expiry(plan, now, chosen.expires_at, values))


def generation_fields(*, domain: str, username: str, password: str, file_expiry: datetime,
                      message: str = '', ssh_host: str = policy.HOST,
                      ssh_port: int | str = policy.PORT) -> dict:
    """Paramètres passés à GenerationFields : les mêmes champs que pour MTN, seules les valeurs changent.

    SNI volontairement absent (le modèle valide garde le sien). Message vide = valeur du modèle conservée.
    """
    return {
        'payload': policy.payload_for(domain),
        'sni': '',
        'message': message,
        'expiry_timestamp': int(policy.utc(file_expiry).timestamp()),
        'ssh_host': str(ssh_host),
        'ssh_port': str(ssh_port),
        'ssh_ssl_port': str(ssh_port),
        'ssh_username': username,
        'ssh_password': password,
    }


def caption(prefix: str, account_id: int, duration: timedelta, quota_line: str) -> str:
    """Légende envoyée avec le fichier : pas de nom de protocole ni d'adresse."""
    return (f'🍊 ORANGE ILLIMITÉ — {prefix}{account_id}\n'
            f'⏱ Durée prévue : {format_duration(duration)}\n'
            f'{quota_line}\n\n'
            'Si le fichier ne fonctionne pas, régénérez-en un en choisissant un autre serveur.')


def quota_line(plan: str, used_after: int, values: dict) -> str:
    raw = values[f'{normalize_plan(plan)}_quota']
    window = values['quota_window_hours']
    if raw == 'unlimited':
        return '📊 Générations : illimitées'
    return f'📊 Fichiers utilisés : {used_after}/{raw} sur les {window} dernières heures'


def stock_summary(accounts: Sequence[AccountView], now: datetime, values: dict) -> dict:
    """Distingue : non expirés, ≥ fenêtre de quota restante (24 h), connexion vérifiée."""
    now = policy.utc(now)
    alive = [a for a in accounts if policy.utc(a.expires_at) > now]
    window = timedelta(hours=int(values['quota_window_hours']))
    long_lived = [a for a in alive if policy.utc(a.expires_at) - now >= window]
    verified = [a for a in long_lived if a.verified]
    served = usable(accounts, now, int(values['min_serve_minutes']))
    return {
        'unexpired': len(alive),
        'serveable': len(served),
        'long_lived': len(long_lived),
        'verified_long_lived': len(verified),
        'premium_reserved': policy.reserved_count(len(served), int(values['premium_pool_pct'])),
        'below_min': len(long_lived) < int(values['stock_min']),
        'below_target': len(long_lived) < int(values['stock_target']),
    }


# --- callbacks Telegram (64 octets max) -------------------------------------
CB_MENU, CB_PREMIUM = 'o2m', 'o2prem'


def cb_app(app: str) -> str:
    return f'o2a:{app}'


def cb_server(app: str, account_id: int) -> str:
    return f'o2s:{app}:{account_id}'


def parse_callback(data: str) -> tuple[str, str | None, int | None] | None:
    """-> (action, app, account_id) ; action ∈ menu | premium | app | server."""
    if data == CB_MENU:
        return 'menu', None, None
    if data == CB_PREMIUM:
        return 'premium', None, None
    parts = data.split(':')
    if len(parts) == 2 and parts[0] == 'o2a' and parts[1] in APPS:
        return 'app', parts[1], None
    if len(parts) == 3 and parts[0] == 'o2s' and parts[1] in APPS and parts[2].isdigit():
        return 'server', parts[1], int(parts[2])
    return None
