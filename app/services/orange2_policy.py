"""Orange 2 policy, separate from the existing Orange quotas and codecs."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from string import Formatter
import math
import re

@dataclass(frozen=True)
class Setting:
    default: str
    kind: str = 'int'
    minimum: int = 0
    maximum: int = 100000

SETTINGS = {
    'free_quota': Setting('1'),                          # 1 fichier par semaine
    'premium_quota': Setting('3'),                       # 3 fichiers par semaine
    'premiumplus_quota': Setting('unlimited', 'quota'),  # Illimité
    'free_hours': Setting('24', minimum=1, maximum=96),
    'premium_hours': Setting('24', minimum=1, maximum=96),
    'premiumplus_hours': Setting('96', minimum=1, maximum=8760),
    'quota_window_hours': Setting('168', minimum=1, maximum=8760),  # Fenêtre glissante de 7 jours (168 h)
    'premium_pool_pct': Setting('60', maximum=100),
    'darktunnel_enabled': Setting('0', minimum=0, maximum=1),
    'min_serve_minutes': Setting('30', minimum=1, maximum=1440),
    'server_prefix': Setting('Srv-', 'prefix'),
    'stock_min': Setting('10', minimum=1, maximum=1000),
    'stock_target': Setting('15', minimum=1, maximum=1000),
    'admin_username': Setting('@vpn_files_generator', 'username'),
    'button_text': Setting('✨ 🚀 𝐎𝐑𝐀𝐍𝐆𝐄 𝐈𝐋𝐋𝐈𝐌𝐈𝐓𝐄́ (𝟒 𝐉𝐎𝐔𝐑𝐒) 🚀 ✨', 'text'),
    'block_free': Setting(
        'Votre quota Orange gratuit est atteint : {used}/{limit} fichier sur les 7 derniers jours ({window_hours} h).\n\n'
        '⭐ <b>Premium</b> : {premium_quota} fichiers par semaine, valables {premium_hours} h.\n'
        '👑 <b>Premium Plus</b> : générations <b>{plus_quota}</b>, fichiers valables jusqu’à {plus_hours} h.\n\n'
        'Passez au Premium pour continuer à télécharger sans attendre !',
        'template'
    ),
    'block_premium': Setting(
        'Votre quota Orange Premium est atteint : {used}/{limit} fichiers sur les 7 derniers jours ({window_hours} h).\n\n'
        '👑 Passez à <b>Premium Plus</b> : générations <b>{plus_quota}</b> et durée maximale jusqu’à {plus_hours} h.\n'
        'Contactez l’administrateur pour passer au niveau supérieur.',
        'template'
    ),
    'server_message': Setting(
        '{count} serveurs disponibles. Veuillez en sélectionner un :\n\n'
        '💡 Si la connexion ralentit, vous pouvez générer un autre fichier en choisissant un serveur différent.',
        'template'
    ),
}
FIELDS = {'used', 'limit', 'window_hours', 'premium_quota', 'premium_hours', 'plus_quota', 'plus_hours', 'count'}

def validate(key, value):
    spec = SETTINGS[key]
    value = value.strip()
    if spec.kind == 'username':
        if not re.fullmatch(r'@?[A-Za-z][A-Za-z0-9_]{4,31}', value):
            raise ValueError('Pseudo Telegram attendu : @nom_admin (5 à 32 caractères).')
        return '@' + value.lstrip('@')
    if spec.kind == 'prefix':
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,12}', value):
            raise ValueError('Préfixe : 1 à 12 caractères (lettres, chiffres, - _ .).')
        return value
    if spec.kind in ('text', 'template'):
        if not value or len(value) > 3000:
            raise ValueError('Texte attendu : 1 à 3000 caractères.')
        if spec.kind == 'template':
            for _, field, fmt, conversion in Formatter().parse(value):
                if field is not None and (field not in FIELDS or fmt or conversion):
                    raise ValueError('Variable de message inconnue ou format non autorisé.')
        return value
    if spec.kind == 'quota' and value.lower() in ('unlimited', 'illimite', 'illimité'):
        return 'unlimited'
    try:
        number = int(value)
    except ValueError as exc:
        raise ValueError('Entier attendu' + (' ou unlimited.' if spec.kind == 'quota' else '.')) from exc
    if not spec.minimum <= number <= spec.maximum:
        raise ValueError(f'Valeur attendue entre {spec.minimum} et {spec.maximum}.')
    return str(number)

def defaults():
    return {key: spec.default for key, spec in SETTINGS.items()}

def check_consistency(values):
    if int(values['stock_target']) < int(values['stock_min']):
        raise ValueError('Le stock cible doit être supérieur ou égal au stock minimum.')

def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

@dataclass(frozen=True)
class Quota:
    limit: int | None
    used: int
    remaining: int | None
    allowed: bool
    retry_at: datetime | None

def quota_status(plan, events, now, values):
    if plan not in ('free', 'premium', 'premiumplus'):
        raise ValueError('Formule inconnue.')
    now = utc(now)
    window = timedelta(hours=int(values['quota_window_hours']))
    recent = sorted(utc(event) for event in events if now - window < utc(event) <= now)
    raw = values[f'{plan}_quota']
    limit = None if raw == 'unlimited' else int(raw)
    remaining = None if limit is None else max(0, limit - len(recent))
    allowed = limit is None or remaining > 0
    retry = None
    if not allowed and limit and len(recent) >= limit:
        retry = recent[len(recent) - limit] + window
    return Quota(limit, len(recent), remaining, allowed, retry)

def file_expiry(plan, now, account_expiry, values):
    if plan not in ('free', 'premium', 'premiumplus'):
        raise ValueError('Formule inconnue.')
    now, expiry = utc(now), utc(account_expiry)
    if expiry <= now:
        raise ValueError('Compte expiré.')
    return min(now + timedelta(hours=int(values[f'{plan}_hours'])), expiry)

def reserved_count(total, percent):
    if total < 0 or not 0 <= percent <= 100:
        raise ValueError('Stock ou pourcentage invalide.')
    return math.ceil(total * percent / 100)

def pool_allowed(plan, pool):
    if plan not in ('free', 'premium', 'premiumplus') or pool not in ('standard', 'premium'):
        raise ValueError('Formule ou pool inconnu.')
    return pool == 'standard' or plan in ('premium', 'premiumplus')

HOST = '18.64.211.67'
PORT = 80
DOMAINS = 'FoxNews.com;www.epicgames.com;us.shop.battle.net;unity3d.com;www.icloud.com;www.bing.com;www.samsung.com;store.nintendo.com.br;www.garena.com;n41-06-05.opera-mini.net'
PAYLOAD = ('GET / HTTP/1.1[crlf]' + DOMAINS + '[crlf]Host: m.batch.com[crlf][crlf]'
           'X / HTTP/1.1[crlf]' + DOMAINS + '[crlf]Host: [host][crlf][crlf]'
           'GET /tieme HTTP/1.1[crlf]Host: HOST_DE_CONNEXION[crlf]'
           'Backend: crashlyticsreports-pa.googleapis.com[crlf]Upgrade: websocket[crlf]'
           'Connection: Upgrade[crlf]User-agent:[ua][crlf][crlf]')

def payload_for(host):
    if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?', host):
        raise ValueError('Domaine de connexion invalide.')
    return PAYLOAD.replace('HOST_DE_CONNEXION', host)
