from __future__ import annotations

VPN_BUTTONS = {
    "EHI": "ehi",
    "Dark Tunnel": "darktunnel",
    "NetMod": "netmod",
    "HA Tunnel": "hat",
    "SocksIP": "socksip",
    "ZIVPN": "zivpn",
    "NPV Tunnel": "npvt",
}

# Label mis en valeur pour le nouvel Orange 4 jours
ORANGE2_KEYBOARD_LABEL = "✨ 🚀 𝐎𝐑𝐀𝐍𝐆𝐄 𝐈𝐋𝐋𝐈𝐌𝐈𝐓𝐄́ (𝟒 𝐉𝐎𝐔𝐑𝐒) 🚀 ✨"
ORANGE_KEYBOARD_LABEL = "🍊 ORANGE ILLIMITE RAPIDE ⚡"


def vpn_keyboard() -> list[list[str]]:
    """Clavier /gen : Orange 4 jours mis en avant en TOUTE PREMIÈRE LIGNE pleine largeur."""
    return [
        [ORANGE2_KEYBOARD_LABEL],
        [ORANGE_KEYBOARD_LABEL],
        ["EHI", "Dark Tunnel"],
        ["NetMod", "HA Tunnel"],
        ["SocksIP", "ZIVPN"],
        ["NPV Tunnel"],
    ]


def is_orange2_button_text(text: str | None) -> bool:
    """Détecte tout clic sur le bouton Orange 4 jours (Unicode stylé ou standard)."""
    if not text:
        return False
    t = text.strip()
    return (
        t == ORANGE2_KEYBOARD_LABEL
        or "4 J" in t.upper()
        or "4J" in t.upper()
        or "4 JOUR" in t.upper()
        or "𝟒" in t
        or "ORANGE ILLIMITÉ — NOUVEAU" in t.upper()
        or "ORANGE ILLIMITE — NOUVEAU" in t.upper()
    )


def choices_keyboard(values: list[str]) -> list[list[str]]:
    return [[value] for value in values]


def vpn_type_from_text(text: str) -> str | None:
    return VPN_BUTTONS.get(text.strip())
