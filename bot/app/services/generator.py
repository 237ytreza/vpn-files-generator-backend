from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from app.plugins.external import run_codec_script
from app.plugins.registry import CodecRegistry

from .field_mapper import apply_fields, map_netmod_plaintext
from .fields import GenerationFields
from .storage import atomic_replace, sha256_file, temporary_output


LogFn = Callable[[str], None]


@dataclass(slots=True)
class GeneratedArtifact:
    vpn_type: str
    path: Path
    sha256: str
    size: int
    verified: bool
    modified_template_path: Path | None = None
    logs: list[str] = field(default_factory=list)


class GenerationError(RuntimeError):
    pass


class GeneratorService:
    """Flux STRICT de generation (aucune etape de dechiffrement) :

    1) recuperer le template plaintext (JSON / txt avec #NM-META)
    2) modifier les parametres en conservant le format des valeurs originales
    3) enregistrer le template modifie dans un nouveau fichier
    4) executer le script de chiffrement (boite noire) -> fichier VPN
    5) le handler envoie le fichier a l'utilisateur

    Equivalent Windows :
      python3 chiffrer-netmod.py fichier_modifie.txt sortie.nm
      python3 encrypt-final-ehi.py fichier_modifie.json
      python3 chiffrer-darktunnel-final.py fichier_modifie.json sortie.dark
      python3 chiffrer-hat.py fichier_modifie.json sortie.hat
    """

    ENCRYPT_SCRIPTS = {
        "netmod": "netmod final/chiffrer-netmod.py",
        "darktunnel": "dark tunnel final/chiffrer-darktunnel-final.py",
        "ehi": "http injector final/encrypt-final-ehi.py",
        "hat": "ha tunnel final/chiffrer-hat.py",
        "socksip": "socksip final/json2sip.py",
    }
    BUNDLE_FOR = {
        "ehi": "http injector final/template-ehi.bundle.json",
    }
    EXTENSIONS = {
        "netmod": ".nm",
        "darktunnel": ".dark",
        "ehi": ".ehi",
        "hat": ".hat",
        "socksip": ".sip",
        "zivpn": ".ziv",
        "npvt": ".npvt",
    }

    def __init__(
        self,
        registry: CodecRegistry,
        output_dir: Path,
        project_root: Path | None = None,
    ) -> None:
        self.registry = registry
        self.output_dir = output_dir
        self.project_root = project_root or Path(__file__).resolve().parents[2]

    def _log(self, logs: list[str], msg: str, log: LogFn | None) -> None:
        logs.append(msg)
        if log is not None:
            try:
                log(msg)
            except Exception:
                pass

    @staticmethod
    def safe_filename(value: str, extension: str) -> str:
        stem = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip(".-") or "vpn-file"
        if not stem.endswith(extension):
            stem += extension
        return stem

    def _script(self, relative: str) -> Path:
        path = self.project_root / relative
        if not path.is_file():
            raise GenerationError(f"Script de chiffrement introuvable: {path}")
        return path

    def _generate_hat(
        self,
        template: Path,
        fields: GenerationFields,
        destination: Path,
        work_dir: Path,
        logs: list[str],
        log: LogFn | None,
    ) -> GeneratedArtifact:
        """Generation HA Tunnel alignee sur NetMod / Dark Tunnel :

        1) lire le template clair template-hat.json
        2) injecter payload / SNI / serveur / message / expiration
        3) ecrire template_modifie.json
        4) python chiffrer-hat.py template_modifie.json sortie.hat
        """
        if template.is_dir():
            candidates = [template / "template-hat.json", *sorted(template.glob("*.json"))]
            template_file = next((p for p in candidates if p.is_file()), None)
        else:
            template_file = template if template.suffix == ".json" else None
        if template_file is None or not template_file.is_file():
            raise GenerationError(
                f"Template HA Tunnel clair introuvable (template-hat.json) dans {template}"
            )
        self._log(logs, f"[1/4] Template HA Tunnel: {template_file}", log)
        try:
            data = json.loads(template_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise GenerationError(f"Template HA Tunnel invalide: {exc}") from exc

        from app.plugins.base import VPNProfile

        profile = apply_fields(VPNProfile("hat", data, {}), fields)
        modified_path = work_dir / "template_modifie.json"
        modified_path.write_text(
            json.dumps(profile.values, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self._log(logs, f"[2/4] Template modifie: {modified_path.name}", log)

        script = self._script(self.ENCRYPT_SCRIPTS["hat"])
        out_path = work_dir / destination.name
        self._log(
            logs,
            f"[3/4] Commande: python {script.name} {modified_path.name} {out_path.name}",
            log,
        )
        try:
            codec_out = run_codec_script(
                script, [str(modified_path), str(out_path)], work_dir
            )
        except Exception as exc:
            raise GenerationError(f"chiffrer-hat.py a echoue: {exc}") from exc
        if codec_out:
            self._log(logs, f"[3/4] Sortie script:\n{codec_out}", log)
        if not out_path.is_file() or out_path.stat().st_size == 0:
            raise GenerationError("chiffrer-hat.py n'a produit aucun .hat")

        admin_template = self.output_dir / f"{destination.name}.template.json"
        try:
            shutil.copy2(modified_path, admin_template)
        except OSError:
            admin_template = None

        final = atomic_replace(out_path, destination)
        self._log(logs, f"[4/4] Artifact final: {final} ({final.stat().st_size} octets)", log)
        return GeneratedArtifact(
            vpn_type="hat",
            path=final,
            sha256=sha256_file(final),
            size=final.stat().st_size,
            verified=True,
            modified_template_path=admin_template,
            logs=logs,
        )

    @staticmethod
    def socksip_mode(country: str, network: str) -> str:
        """udp pour Camtel / Moov CI / Vodafone|Vodacom RDC ; sinon ssh."""
        c = (country or "").strip().lower()
        n = (network or "").strip().lower()
        if n == "camtel":
            return "udp"
        if "ivoire" in c and n == "moov":
            return "udp"
        if c in {"rdc", "congo"} and n in {"vodafone", "vodacom"}:
            return "udp"
        return "ssh"

    @staticmethod
    def zivpn_mode(country: str, network: str) -> str:
        """UDP: Camtel, Moov, Vodafone/Vodacom ; SSH: MTN/Orange (et défaut)."""
        n = (network or "").strip().lower()
        if n in {"camtel", "moov", "vodafone", "vodacom"}:
            return "udp"
        return "ssh"

    @staticmethod
    def expire_file_ms(file_days: int) -> int:
        """expireFile SocksIP = minuit UTC dans file_days jours, en millisecondes."""
        from datetime import datetime, timedelta, timezone

        days = max(1, int(file_days))
        target = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        ) + timedelta(days=days)
        return int(target.timestamp() * 1000)

    def _generate_socksip(
        self,
        template: Path,
        fields: GenerationFields,
        destination: Path,
        work_dir: Path,
        logs: list[str],
        log: LogFn | None,
    ) -> GeneratedArtifact:
        """SocksIP : template JSON → modif champs → json2sip.py --rebuild → .sip."""
        mode = (getattr(fields, "socksip_mode", None) or "ssh").strip().lower()
        if mode not in {"ssh", "udp"}:
            mode = "ssh"

        # Si le template passé est le défaut SSH, basculer vers UDP si besoin
        if mode == "udp":
            udp_tpl = self.project_root / "socksip final" / "template_udp.json"
            if udp_tpl.is_file():
                template = udp_tpl
        elif not template.is_file():
            template = self.project_root / "socksip final" / "template_ssh.json"

        if not template.is_file():
            raise GenerationError(f"Template SocksIP introuvable: {template}")

        self._log(
            logs,
            f"[1/4] SocksIP mode={mode} template={template.name}",
            log,
        )
        doc = json.loads(template.read_text(encoding="utf-8"))
        if "config" not in doc or not isinstance(doc["config"], dict):
            raise GenerationError("Template SocksIP invalide: clé config manquante")

        cfg = doc["config"]
        # Mensaje : jamais modifié, valeur du template conservée.
        expire_ms = int(getattr(fields, "expire_file_ms", 0) or 0)
        if expire_ms <= 0:
            ts = int(fields.expiry_timestamp or 0)
            expire_ms = ts * 1000 if ts < 10_000_000_000 else ts

        cfg["expireFile"] = int(expire_ms)

        if mode == "ssh":
            cfg["Payload"] = str(fields.payload or "")
            self._log(
                logs,
                f"[2/4] SSH: Mensaje inchangé Payload({len(fields.payload)}) expireFile={expire_ms}",
                log,
            )
        else:
            # Mode UDP Request : template_udp.json
            # start = remotePortUDP=1, end = endPort=65535 (deux champs int séparés)
            cfg["TypeTunnel"] = "5"
            cfg["UDPRequestType"] = "1"
            cfg["CustomServerUDP"] = str(fields.ssh_host or "")
            cfg["CustomUSernameUDP"] = str(fields.ssh_username or "")
            cfg["CustomPasswordUDP"] = str(fields.ssh_password or "")
            cfg["remotePortUDP"] = "1"      # startPort
            cfg["endPort"] = "65535"        # endPort
            self._log(
                logs,
                f"[2/4] UDP Request: server={fields.ssh_host!r} user={fields.ssh_username!r} "
                f"startPort=1 endPort=65535 TypeTunnel=5 UDPRequestType=1 "
                f"Mensaje inchangé expireFile={expire_ms}",
                log,
            )

        modified_path = work_dir / f"socksip_{mode}_modifie.json"
        modified_path.write_text(
            json.dumps(doc, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._log(
            logs,
            f"[2/4] JSON modifié → {modified_path.name} ({modified_path.stat().st_size} o)",
            log,
        )

        script = self._script(self.ENCRYPT_SCRIPTS["socksip"])
        out_sip = work_dir / "out.sip"
        self._log(logs, f"[3/4] json2sip.py --rebuild {modified_path.name}", log)
        try:
            run_codec_script(
                script,
                [str(modified_path), str(out_sip), "--rebuild"],
                work_dir,
            )
        except Exception as exc:
            raise GenerationError(f"json2sip.py a échoué: {exc}") from exc

        if not out_sip.is_file() or out_sip.stat().st_size < 32:
            raise GenerationError("json2sip.py n'a pas produit de .sip valide")

        self._log(
            logs,
            f"[3/4] .sip produit: {out_sip.stat().st_size} octets",
            log,
        )

        admin_template = self.output_dir / f"{destination.name}.socksip-modifie.json"
        try:
            shutil.copy2(modified_path, admin_template)
        except OSError:
            admin_template = modified_path

        final = destination
        atomic_replace(out_sip, final)
        self._log(
            logs,
            f"[4/4] Artifact final: {final.name} ({final.stat().st_size} o)",
            log,
        )
        return GeneratedArtifact(
            vpn_type="socksip",
            path=final,
            sha256=sha256_file(final),
            size=final.stat().st_size,
            verified=True,
            modified_template_path=admin_template,
            logs=logs,
        )


    def _generate_zivpn(
        self,
        template_path: Path,
        fields: GenerationFields,
        destination: Path,
        log: Callable[[str], None] | None = None,
    ) -> GeneratedArtifact:
        """Génère un .ziv via generate_ziv.py (boîte noire, import module)."""
        import importlib.util

        logs: list[str] = []
        mode = (getattr(fields, "zivpn_mode", None) or "ssh").strip().lower()
        if mode not in {"ssh", "udp"}:
            mode = "ssh"

        tpl = Path(template_path) if template_path and Path(template_path).is_file() else (
            self.project_root / "zivpn final" / "template.json"
        )
        if not tpl.is_file():
            raise GenerationError(f"Template ZIVPN introuvable: {tpl}")

        script = self.project_root / "zivpn final" / "generate_ziv.py"
        if not script.is_file():
            raise GenerationError(f"Script generate_ziv.py introuvable: {script}")

        expire_ms = int(getattr(fields, "expire_file_ms", 0) or 0)
        if expire_ms <= 0:
            ts = int(fields.expiry_timestamp or 0)
            expire_ms = ts * 1000 if ts and ts < 10_000_000_000 else (ts or self.expire_file_ms(2))

        self._log(logs, f"[1/4] ZIVPN mode={mode} template={tpl.name}", log)

        work_dir = destination.parent
        work_dir.mkdir(parents=True, exist_ok=True)
        out_ziv = destination.with_suffix(".ziv")
        json_out = work_dir / f"{destination.stem}.ziv-modifie.json"

        # Import dynamique (ne pas modifier generate_ziv.py)
        spec = importlib.util.spec_from_file_location("generate_ziv_mod", script)
        if spec is None or spec.loader is None:
            raise GenerationError("Impossible de charger generate_ziv.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        extra: dict[str, str] = {
            "beta": str(int(expire_ms)),
        }
        message = fields.message or None  # file.msg (option B)

        if mode == "ssh":
            host = str(fields.ssh_host or "").strip()
            port_s = str(fields.ssh_ssl_port or fields.ssh_port or "443").strip() or "443"
            try:
                port = int(port_s)
            except ValueError:
                port = 443
            user = str(fields.ssh_username or "").strip()
            password = str(fields.ssh_password or "").strip()
            ssh_allinone = f"{user}:{password}@{host}:{port}" if user and password and host else None
            proxy = f"{host}:{port}" if host else None
            sni = str(fields.sni or "").strip() or None
            if fields.payload:
                extra["proxyPayload"] = str(fields.payload)
            if sni:
                extra["sniHost"] = sni
            self._log(
                logs,
                f"[2/4] SSH host={host}:{port} user={user} sni={sni!r} "
                f"payload_len={len(fields.payload or '')} beta={expire_ms}",
                log,
            )
            self._log(logs, "[3/4] Appel generate_ziv (ssh)", log)
            mod.generate_ziv(
                json_file=tpl,
                protocol="ssh",
                host=host or "0.0.0.0",
                port=port,
                ssh_allinone=ssh_allinone,
                proxy=proxy,
                sni=sni,
                message=message,
                output=out_ziv,
                save_json=True,
                json_output=json_out,
                extra_entries=extra,
            )
        else:
            # UDP ZIVPN : sshServer, udpserver et sshAllinOne = compte zivpn_udp_accounts
            host = str(fields.ssh_host or "").strip()
            user = str(fields.ssh_username or "").strip()
            password = str(fields.ssh_password or "").strip()
            udp_port = str(fields.ssh_ssl_port or fields.ssh_port or "1-65535").strip() or "1-65535"
            udp_auth = password or None
            if host:
                extra["sshServer"] = host
                extra["udpserver"] = host
            if user and password and host:
                extra["sshAllinOne"] = f"{user}:{password}@{host}:{udp_port}"
            self._log(
                logs,
                f"[2/4] UDP server={host!r} sshAllinOne={extra.get('sshAllinOne')!r} beta={expire_ms}",
                log,
            )
            self._log(logs, "[3/4] Appel generate_ziv (udp)", log)
            mod.generate_ziv(
                json_file=tpl,
                protocol="udp",
                host=host or "0.0.0.0",
                port=None,
                udp_auth=udp_auth,
                message=message,
                output=out_ziv,
                save_json=True,
                json_output=json_out,
                extra_entries=extra,
            )

        if not out_ziv.is_file() or out_ziv.stat().st_size < 16:
            raise GenerationError(f"Fichier .ziv non produit: {out_ziv}")

        # copie admin template
        admin_template = self.output_dir / f"{destination.name}.ziv-modifie.json"
        if json_out.is_file():
            shutil.copy2(json_out, admin_template)

        digest = sha256_file(out_ziv)
        size = out_ziv.stat().st_size
        self._log(
            logs,
            f"[4/4] Fichier VPN produit: {out_ziv.name} ({size} octets) sha256={digest[:16]}…",
            log,
        )
        return GeneratedArtifact(
            vpn_type="zivpn",
            path=out_ziv,
            sha256=digest,
            size=size,
            verified=True,
            modified_template_path=admin_template if admin_template.is_file() else None,
            logs=logs,
        )


    def _generate_npvt(
        self,
        template: Path,
        fields: GenerationFields,
        destination: Path,
        work_dir: Path,
        logs: list[str],
        log: LogFn | None,
    ) -> GeneratedArtifact:
        """NPV Tunnel (.npvt) via NPVT_codec (white-box AES-CTR in-process)."""
        import sys
        from datetime import datetime, timezone

        codec_dir = self.project_root / "npv tunnel final"
        if str(codec_dir) not in sys.path:
            sys.path.insert(0, str(codec_dir))
        try:
            import NPVT_codec as npvt_codec
        except Exception as exc:
            raise GenerationError(f"NPVT_codec import impossible: {exc}") from exc

        if not template.is_file():
            alt = self.project_root / "templates" / "npvt" / "template-npvt.json"
            if alt.is_file():
                template = alt
        if not template.is_file():
            raise GenerationError(f"Template NPVT introuvable: {template}")

        if template.suffix.lower() == ".npvt":
            dump = npvt_codec.decrypt_file(template.read_bytes())
        else:
            dump = json.loads(template.read_text(encoding="utf-8"))

        try:
            exp_ts = int(fields.expiry_timestamp)
            expiry_iso = datetime.fromtimestamp(exp_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            expiry_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        payload = fields.payload or ""
        sni = fields.sni or ""
        message = fields.message or "VPN Files Generator"
        remarks = f"VFG-{sni[:24]}" if sni else "VPN Files Generator"

        mod = npvt_codec.apply_modifications(
            dump,
            payload=payload or None,
            sni=sni or None,
            message=message,
            expiry=expiry_iso,
            remarks=remarks,
        )
        for item in mod.get("configs") or []:
            if not isinstance(item, dict):
                continue
            ssh = item.get("sshConfig")
            if not isinstance(ssh, dict):
                continue
            if fields.ssh_host:
                ssh["sshHost"] = fields.ssh_host
                port = fields.ssh_port or ssh.get("sshPort") or 22
                try:
                    port_int = int(port)
                except (TypeError, ValueError):
                    port_int = 22
                item["address"] = f"{fields.ssh_host}:{port_int}"
                ssh["sshPort"] = port_int
            if fields.ssh_username:
                # Clés officielles NapsternetV + alias legacy
                ssh["sshUsername"] = fields.ssh_username
                ssh["sshUser"] = fields.ssh_username
            if fields.ssh_password:
                ssh["sshPassword"] = fields.ssh_password
                ssh["sshPass"] = fields.ssh_password

        self._log(logs, f"[1/3] NPVT template configs={len(mod.get('configs') or [])}", log)
        out_bytes = npvt_codec.encrypt_file(mod, preserve_ivs=True)
        out_path = work_dir / "out.npvt"
        out_path.write_bytes(out_bytes)
        self._log(logs, f"[2/3] encrypt OK size={len(out_bytes)}", log)

        check = npvt_codec.decrypt_file(out_bytes)
        if not check.get("configs"):
            raise GenerationError("NPVT: configs vides après chiffrement")
        self._log(logs, f"[3/3] verify OK expiry={check.get('meta', {}).get('expiryDate')}", log)

        admin_template = self.output_dir / f"{destination.name}.npvt-modifie.json"
        try:
            admin_template.write_text(json.dumps(mod, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            admin_template = None

        atomic_replace(out_path, destination)
        return GeneratedArtifact(
            vpn_type="npvt",
            path=destination,
            sha256=sha256_file(destination),
            size=destination.stat().st_size,
            verified=True,
            modified_template_path=admin_template,
            logs=logs,
        )


    def generate(
        self,
        vpn_type: str,
        template: Path,
        fields: GenerationFields,
        filename: str | None = None,
        log: LogFn | None = None,
    ) -> GeneratedArtifact:
        logs: list[str] = []
        extension = self.EXTENSIONS.get(vpn_type)
        if extension is None:
            extension = self.registry.get(vpn_type).extension
        destination_name = self.safe_filename(
            filename or f"generated-{vpn_type}", extension
        )
        destination = self.output_dir / destination_name

        work = temporary_output(self.output_dir, ".work")
        work_dir = Path(work.name)
        work.close()
        if work_dir.exists():
            work_dir.unlink()
        work_dir.mkdir(parents=True, exist_ok=True)

        if vpn_type == "hat":
            try:
                return self._generate_hat(
                    template, fields, destination, work_dir, logs, log
                )
            except Exception:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)
                raise
            finally:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)

        if vpn_type == "zivpn":
            try:
                return self._generate_zivpn(
                    template, fields, destination, log=log
                )
            except Exception as exc:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)
                raise GenerationError(f"Génération zivpn échouée: {exc}") from exc
            finally:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)

        if vpn_type == "npvt":
            try:
                return self._generate_npvt(
                    template, fields, destination, work_dir, logs, log
                )
            except Exception:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)
                raise
            finally:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)

        if vpn_type == "socksip":
            try:
                return self._generate_socksip(
                    template, fields, destination, work_dir, logs, log
                )
            except Exception:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)
                raise
            finally:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)

        modified_path: Path | None = None
        encrypted_path: Path | None = None

        try:
            # 1) Recuperation du template plaintext
            if not template.is_file():
                raise GenerationError(f"Template introuvable: {template}")
            self._log(
                logs,
                f"[1/4] Template source: {template} ({template.stat().st_size} octets)",
                log,
            )
            raw_text = template.read_text(encoding="utf-8")
            self._log(logs, f"[1/4] Template lu OK — {len(raw_text)} caracteres", log)

            # 2) Modification des parametres (format identique a l'original)
            self._log(logs, f"[2/4] Application des champs pour {vpn_type}…", log)
            self._log(
                logs,
                f"[2/4] Champs: host={fields.ssh_host!r} port={fields.ssh_port!r} "
                f"ssl={fields.ssh_ssl_port!r} user={fields.ssh_username!r} "
                f"payload_len={len(fields.payload)} sni={fields.sni!r} "
                f"expiry={fields.expiry_timestamp}",
                log,
            )

            if vpn_type == "netmod":
                modified_text = map_netmod_plaintext(raw_text, fields)
                modified_path = work_dir / "template_modifie.txt"
                # Écriture binaire UTF-8 LF pure (pas de traduction newline OS)
                modified_path.write_bytes(modified_text.encode("utf-8"))
                self._log(
                    logs,
                    f"[2/4] NetMod plaintext modifie — {modified_path.stat().st_size} octets",
                    log,
                )
            elif vpn_type == "darktunnel":
                data = json.loads(raw_text)
                from app.plugins.base import VPNProfile

                profile = VPNProfile("darktunnel", data, {})
                apply_fields(profile, fields)
                modified_path = work_dir / "template_modifie.json"
                modified_path.write_text(
                    json.dumps(profile.values, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                self._log(
                    logs,
                    f"[2/4] DarkTunnel JSON modifie — {modified_path.stat().st_size} octets",
                    log,
                )
            elif vpn_type == "ehi":
                data = json.loads(raw_text)
                from app.plugins.base import VPNProfile

                profile = VPNProfile("ehi", data, {})
                apply_fields(profile, fields)
                modified_path = work_dir / "template_modifie.json"
                modified_path.write_text(
                    json.dumps(profile.values, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                bundle_src = self.project_root / self.BUNDLE_FOR["ehi"]
                if not bundle_src.is_file():
                    raise GenerationError(f"Bundle EHI introuvable: {bundle_src}")
                bundle_dst = work_dir / "template_modifie.bundle.json"
                shutil.copy2(bundle_src, bundle_dst)
                self._log(
                    logs,
                    f"[2/4] EHI JSON modifie + bundle copie ({bundle_dst.stat().st_size} octets)",
                    log,
                )
            else:
                raise GenerationError(f"VPN non supporte: {vpn_type}")

            # 3) Confirmation enregistrement
            self._log(logs, f"[3/4] Template modifie enregistre: {modified_path}", log)
            preview = modified_path.read_text(encoding="utf-8")[:500]
            self._log(logs, f"[3/4] Apercu template modifie (500 car):\n{preview}", log)

            # 4) Execution du script de chiffrement UNIQUEMENT (pas de dechiffrement)
            script = self._script(self.ENCRYPT_SCRIPTS[vpn_type])
            self._log(
                logs,
                f"[4/4] Commande: {script.name} {modified_path.name}",
                log,
            )

            if vpn_type == "netmod":
                encrypted_path = work_dir / "output.nm"
                codec_out = run_codec_script(
                    script, [str(modified_path), str(encrypted_path)], work_dir
                )
            elif vpn_type == "darktunnel":
                encrypted_path = work_dir / "output.dark"
                codec_out = run_codec_script(
                    script, [str(modified_path), str(encrypted_path)], work_dir
                )
            elif vpn_type == "ehi":
                codec_out = run_codec_script(script, [str(modified_path)], work_dir)
                encrypted_path = work_dir / "template_modifie.reencrypted.ehi"
            else:
                raise GenerationError(f"VPN non supporte: {vpn_type}")

            if codec_out:
                self._log(logs, f"[4/4] Sortie codec:\n{codec_out}", log)

            if not encrypted_path.is_file() or encrypted_path.stat().st_size == 0:
                raise GenerationError(
                    f"Le script de chiffrement n'a pas produit de fichier valide: {encrypted_path}"
                )
            self._log(
                logs,
                f"[4/4] Fichier VPN produit: {encrypted_path.name} "
                f"({encrypted_path.stat().st_size} octets)",
                log,
            )

            if vpn_type == "netmod":
                admin_template = self.output_dir / f"{destination_name}.template-modifie.txt"
            else:
                admin_template = self.output_dir / f"{destination_name}.template-modifie.json"
            try:
                shutil.copy2(modified_path, admin_template)
            except OSError:
                from tempfile import gettempdir

                admin_template = (
                    Path(gettempdir()) / "vpn-files-generator" / admin_template.name
                )
                admin_template.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(modified_path, admin_template)

            final = atomic_replace(encrypted_path, destination)
            self._log(
                logs,
                f"[OK] Artifact final: {final} ({final.stat().st_size} octets)",
                log,
            )

            return GeneratedArtifact(
                vpn_type=vpn_type,
                path=final,
                sha256=sha256_file(final),
                size=final.stat().st_size,
                verified=False,
                modified_template_path=admin_template,
                logs=logs,
            )
        except Exception as exc:
            self._log(logs, f"[ERR] {type(exc).__name__}: {exc}", log)
            if isinstance(exc, GenerationError):
                raise
            raise GenerationError(f"Generation {vpn_type} echouee: {exc}") from exc
        finally:
            try:
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)
            except OSError:
                pass
