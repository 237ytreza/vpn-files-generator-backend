from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any


class ParamsError(RuntimeError):
    pass


class ParamsService:
    """Charge les paramètres JSON et sélectionne un profil cohérent par pays/réseau."""

    def __init__(self, params_dir: Path) -> None:
        self.params_dir = params_dir

    def _read(self, name: str) -> dict[str, Any]:
        path = self.params_dir / name
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ParamsError(f"Paramètre introuvable ou invalide: {path}") from exc
        if not isinstance(data, dict):
            raise ParamsError(f"Structure invalide: {path}")
        return data

    def _items(self, name: str) -> list[dict[str, Any]]:
        return [item for item in self._read(name)["items"] if isinstance(item, dict)]

    def countries(self) -> list[str]:
        return sorted({str(item["pays"]) for item in self._items("payloads-admin.json") if item.get("pays")})

    def networks(self, country: str) -> list[str]:
        return sorted(
            {
                str(item["reseau"])
                for item in self._items("payloads-admin.json")
                if item.get("pays") == country and item.get("reseau")
            }
        )

    def random_country_network(self) -> tuple[str, str]:
        items = self._items("payloads-admin.json")
        pairs = [(str(i["pays"]), str(i["reseau"])) for i in items if i.get("pays") and i.get("reseau")]
        if not pairs:
            raise ParamsError("Aucun pays/réseau disponible")
        return random.choice(pairs)

    @staticmethod
    def _first(items: list[dict[str, Any]], country: str, network: str) -> dict[str, Any] | None:
        exact = [item for item in items if item.get("pays") == country and item.get("reseau") == network]
        if exact:
            return exact[0]
        fallback = [item for item in items if item.get("pays") == country and item.get("reseau") == "Inconnu"]
        if fallback:
            return fallback[0]
        fallback = [item for item in items if item.get("pays") == "International" and item.get("reseau") == "Inconnu"]
        return fallback[0] if fallback else (items[0] if items else None)

    @staticmethod
    def _random_match(items: list[dict[str, Any]], country: str, network: str) -> dict[str, Any] | None:
        exact = [item for item in items if item.get("pays") == country and item.get("reseau") == network]
        if exact:
            return random.choice(exact)
        fallback = [item for item in items if item.get("pays") == country]
        if fallback:
            return random.choice(fallback)
        intl = [item for item in items if item.get("pays") == "International"]
        if intl:
            return random.choice(intl)
        return random.choice(items) if items else None

    def select(self, country: str, network: str) -> dict[str, Any]:
        """Ancien select (premier match) — conservé pour compat."""
        payload = next(
            (item for item in self._items("payloads-admin.json") if item.get("pays") == country and item.get("reseau") == network),
            None,
        )
        if payload is None:
            raise ParamsError(f"Aucun payload disponible pour {country} / {network}")
        sni = self._first(self._items("sni-admin.json"), country, network)
        message = self._first(self._items("configmessage-admin.json"), country, network)
        durations = self._read("durees-admin.json")
        duration = next((item for item in durations["items"] if item.get("id") == durations.get("default_id")), None)
        if duration is None:
            duration = next((item for item in durations["items"] if item.get("jours") == 2), None)
        if sni is None or message is None or duration is None:
            raise ParamsError(f"Paramètres incomplets pour {country} / {network}")
        return {
            "payload_id": payload.get("id", ""),
            "payload": str(payload.get("payload", "")),
            "sni_id": sni.get("id", ""),
            "sni": str(sni.get("sni", "")),
            "message_id": message.get("id", ""),
            "message": str(message.get("message", "")),
            "duree_id": duration.get("id", "D02"),
            "duree_jours": int(duration.get("jours", 2)),
            "quantite_mo": int(payload.get("quantite_mo", 0) or 0),
        }

    def select_auto(self, country: str, network: str, *, premium: bool, file_days: int) -> dict[str, Any]:
        """Sélection aléatoire après choix pays/réseau.

        Premium : payload quantite_mo >= 200 ou 0 (illimité), sinon hasard.
        Non-premium : hasard total.
        Messages : tirés au hasard dans tout le pool (pas liés pays/réseau).
        """
        payloads = [
            item
            for item in self._items("payloads-admin.json")
            if item.get("pays") == country and item.get("reseau") == network
        ]
        if not payloads:
            raise ParamsError(f"Aucun payload disponible pour {country} / {network}")

        if premium:
            eligible = [
                p
                for p in payloads
                if int(p.get("quantite_mo", 0) or 0) == 0 or int(p.get("quantite_mo", 0) or 0) >= 200
            ]
            pool = eligible or payloads
        else:
            pool = payloads
        payload = random.choice(pool)

        sni = self._random_match(self._items("sni-admin.json"), country, network)
        messages = self._items("configmessage-admin.json")
        message = random.choice(messages) if messages else None
        if sni is None or message is None:
            raise ParamsError(f"Paramètres incomplets pour {country} / {network}")

        return {
            "payload_id": payload.get("id", ""),
            "payload": str(payload.get("payload", "")),
            "sni_id": sni.get("id", ""),
            "sni": str(sni.get("sni", "")),
            "message_id": message.get("id", ""),
            "message": str(message.get("message", "")),
            "duree_id": f"D{file_days:02d}",
            "duree_jours": int(file_days),
            "quantite_mo": int(payload.get("quantite_mo", 0) or 0),
        }

    def footer(self) -> str:
        template = self._read("footer-template.json")
        if not template.get("enabled", True):
            return ""
        groups = self._items("group-links-admin.json")
        contacts = self._items("contacts-admin.json")
        group_lines = [
            str(template.get("group_line_template", '• <a href="{url}">{nom}</a> — {description}')).format(**item)
            for item in sorted(groups, key=lambda item: item.get("display_order", 0))
            if item.get("add_to_message") and item.get("url")
        ]
        contact_lines = []
        for item in contacts:
            contact = f"{item.get('telegram', '')} {item.get('telephone', '')}".strip()
            if contact or template.get("show_empty_sections", False):
                contact_lines.append(
                    str(template.get("contact_line_template", "• {nom} : {telegram}{telephone}")).format(**item)
                )
        groups_section = ""
        if group_lines or template.get("show_empty_sections", False):
            groups_section = str(template.get("groups_section_template", "{groups}")).format(
                groups=str(template.get("line_separator", "<br>")).join(group_lines)
            )
        contacts_section = ""
        if contact_lines or template.get("show_empty_sections", False):
            contacts_section = str(template.get("contacts_section_template", "{contacts}")).format(
                contacts=str(template.get("line_separator", "<br>")).join(contact_lines)
            )
        return str(template.get("layout", "{groups_section}{contacts_section}")).format(
            groups_section=groups_section, contacts_section=contacts_section
        )
