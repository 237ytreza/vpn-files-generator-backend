
from __future__ import annotations

import logging
import random
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker
from telegram import InputFile

from app.bot.schedule_ui import send_publication_intro
from app.db.models import PremiumNudgeLog, ScheduledJob, User
from app.services.accounts import AccountService, country_abbr, utcnow
from app.services.bot_settings import format_ux, get_int_setting, get_setting
from app.services.expiry import expiry_from_days
from app.services.fields import GenerationFields

log = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self, session_factory: async_sessionmaker, services: dict) -> None:
        self.session_factory = session_factory
        self.services = services

    async def run_due(self, bot) -> int:

        try:
            from app.services.activity_log import purge_old_logs
            async with self.session_factory() as session:
                n = await purge_old_logs(session, days=90)
                if n:
                    log.info("activity logs purged: %s", n)
        except Exception:
            log.exception("purge activity logs")
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        accounts = AccountService()
        # Premium alerts
        async with self.session_factory() as session:
            events = await accounts.process_premium_alerts(session)
            await session.commit()
        for tid, kind in events:
            try:
                if kind == "warn":
                    async with self.session_factory() as s:
                        msg = await format_ux(s, "premium_remind")
                    await bot.send_message(tid, msg, parse_mode="HTML")
                else:
                    async with self.session_factory() as s:
                        msg = await format_ux(s, "premium_block")
                    await bot.send_message(
                        tid,
                        "Votre Premium a expiré. Compte standard rétabli.\n" + msg,
                        parse_mode="HTML",
                    )
            except Exception:
                pass

        # Invitations Premium (non-premium), N fois / semaine ISO
        try:
            await self._send_premium_nudges(bot)
        except Exception:
            pass

        async with self.session_factory() as session:
            jobs = (
                await session.execute(
                    select(ScheduledJob)
                    .where(ScheduledJob.enabled.is_(True), ScheduledJob.next_run_at <= now)
                    .order_by(ScheduledJob.next_run_at)
                    .limit(10)
                )
            ).scalars().all()
            job_ids = [j.id for j in jobs]
        count = 0
        for job_id in job_ids:
            await self.run_job(bot, job_id)
            count += 1
        return count

    async def run_job(self, bot, job_id: int) -> None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        async with self.session_factory() as session:
            job = await session.get(ScheduledJob, job_id)
            if job is None or not job.enabled:
                return
            if job.end_at and now > job.end_at:
                job.enabled = False
                job.last_error = "Date de fin atteinte"
                await session.commit()
                return
            try:
                vpn_raw = (job.vpn_types or "random").strip().lower()
                if vpn_raw == "random":
                    vpn_types = [random.choice(["ehi", "netmod", "darktunnel", "hat"])]
                else:
                    vpn_types = [v.strip() for v in vpn_raw.split(",") if v.strip()]
                target_ids = [int(v.strip()) for v in job.target_chat_ids.split(",") if v.strip()]
                settings = self.services["settings"]
                params = self.services["params"]
                ssh_service = self.services["ssh_service"]
                accounts = AccountService()
                generator = self.services["generator"]
                templates = self.services["templates"]

                # Message d'intro + boutons AVANT la 1ère publication de ce run
                for chat_id in target_ids:
                    try:
                        await send_publication_intro(bot, chat_id, session)
                    except Exception:
                        log.exception("send_publication_intro chat=%s", chat_id)

                for file_index in range(max(1, job.files_per_run)):
                    country, network = params.random_country_network()
                    # File duration: use default (scheduled posts not necessarily premium)
                    file_days = settings.default_expiry_days
                    selected = params.select_auto(country, network, premium=False, file_days=file_days)

                    dev_id = job.dev_telegram_id
                    if dev_id:
                        dp = await accounts.pick_dev_payload(session, dev_id, country, network, premium=False)
                        if dp:
                            selected["payload"] = dp.payload
                            selected["payload_id"] = f"DEV-{dp.id}"
                        ds = await accounts.pick_dev_sni(session, dev_id, country, network)
                        if ds:
                            selected["sni"] = ds.sni
                            selected["sni_id"] = f"DEV-{ds.id}"
                        dm = await accounts.pick_dev_message(session, dev_id)
                        if dm:
                            selected["message"] = dm.message

                    # footer Contact générique non fusionné au message de config
                    expiry_timestamp = expiry_from_days(selected["duree_jours"])

                    ssh_info = None
                    account = None
                    if dev_id:
                        dssh = await accounts.pick_dev_ssh(session, dev_id)
                        if dssh:
                            ssh_info = {
                                "host": dssh.host,
                                "ssh_port": dssh.ssh_port,
                                "ssh_ssl_port": dssh.ssh_ssl_port,
                                "ssh_username": dssh.username,
                                "ssh_password": dssh.password,
                            }
                    if ssh_info is None:
                        account = await ssh_service.get_or_create(session)
                        ssh_info = {
                            "host": account.host,
                            "ssh_port": account.ssh_port,
                            "ssh_ssl_port": account.ssh_ssl_port,
                            "ssh_username": account.username,
                            "ssh_password": ssh_service.reveal_password(account),
                        }

                    cc = country_abbr(country)
                    for vpn_type in vpn_types:
                        if vpn_type not in templates:
                            continue
                        use_info = ssh_info
                        zmode = ""
                        smode = ""
                        zrow = None
                        srow = None
                        if vpn_type == "zivpn" and generator.zivpn_mode(country, network) == "udp":
                            from app.services.zivpn_udp_accounts import ZivpnUdpAccountService
                            zrow = await ZivpnUdpAccountService().pick(session)
                            use_info = {
                                "host": zrow.server_ip,
                                "ssh_port": "1-65535",
                                "ssh_ssl_port": "1-65535",
                                "ssh_username": zrow.username,
                                "ssh_password": zrow.password,
                            }
                            zmode = "udp"
                        elif vpn_type == "socksip" and generator.socksip_mode(country, network) == "udp":
                            from app.services.udp_accounts import UdpAccountService
                            srow = await UdpAccountService().pick(session)
                            raw_p = str(getattr(srow, "udp_port", None) or "1").strip()
                            port_ok = raw_p if raw_p.isdigit() else "1"
                            use_info = {
                                "host": srow.server_ip,
                                "ssh_port": port_ok,
                                "ssh_ssl_port": port_ok,
                                "ssh_username": srow.username,
                                "ssh_password": srow.password,
                            }
                            smode = "udp"
                        fields = GenerationFields.from_ssh_account(
                            use_info,
                            payload=selected["payload"],
                            sni=selected["sni"],
                            message=selected["message"],
                            expiry_timestamp=expiry_timestamp,
                        )
                        fields.zivpn_mode = zmode
                        fields.socksip_mode = smode
                        template = templates[vpn_type]
                        fname = f"{cc}_{vpn_type}_{selected['payload_id']}_{job.id}_{file_index}"
                        artifact = generator.generate(vpn_type, template, fields, fname)
                        if zrow is not None:
                            from app.services.zivpn_udp_accounts import ZivpnUdpAccountService
                            await ZivpnUdpAccountService().mark_used(session, zrow)
                        elif srow is not None:
                            from app.services.udp_accounts import UdpAccountService
                            await UdpAccountService().mark_used(session, srow)
                        elif account is not None:
                            await ssh_service.mark_used(session, account)
                        for chat_id in target_ids:
                            await bot.send_document(
                                chat_id=chat_id,
                                document=InputFile(artifact.path.read_bytes(), filename=artifact.path.name),
                                caption=job.caption or f"{country} / {network} / {vpn_type}",
                            )
                        if artifact.path.exists():
                            artifact.path.unlink()
                job.last_error = None
            except Exception as exc:
                job.last_error = str(exc)[-2000:]
            finally:
                job.last_run_at = now
                job.next_run_at = datetime.fromtimestamp(
                    now.timestamp() + job.interval_seconds, tz=timezone.utc
                ).replace(tzinfo=None)
                if job.end_at and job.next_run_at > job.end_at:
                    job.enabled = False
                await session.commit()

    async def _send_premium_nudges(self, bot) -> None:
        """Envoie le message nudge aux non-premium (plafond /semaine ISO)."""
        async with self.session_factory() as session:
            per_week = await get_int_setting(session, "premium_nudge_per_week", 3)
            text = await get_setting(session, "premium_nudge")
            if not text:
                text = await format_ux(session, "premium_invite")
            rows = (
                await session.execute(select(User).order_by(User.id.desc()).limit(200))
            ).scalars().all()
            accounts = AccountService()
            now = utcnow()
            week_id = f"{now.isocalendar()[0]}-W{now.isocalendar()[1]:02d}"
            for u in rows:
                tid = u.telegram_id
                if await accounts.is_premium(session, tid):
                    continue
                sent = await session.scalar(
                    select(PremiumNudgeLog)
                    .where(PremiumNudgeLog.telegram_id == tid)
                    .where(PremiumNudgeLog.week_id == week_id)
                )
                count = int(getattr(sent, "count", 0) or 0) if sent else 0
                if count >= per_week:
                    continue
                try:
                    await bot.send_message(tid, text, parse_mode="HTML")
                except Exception:
                    continue
                if sent:
                    sent.count = count + 1
                    sent.last_sent_at = now
                else:
                    session.add(
                        PremiumNudgeLog(
                            telegram_id=tid,
                            week_id=week_id,
                            count=1,
                            last_sent_at=now,
                        )
                    )
            await session.commit()
