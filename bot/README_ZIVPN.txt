ZIVPN — fichiers à placer dans le repo (même chemins)

1) Supabase SQL Editor → exécuter scripts/zivpn_udp_accounts.sql
2) Commit/push ces fichiers
3) Actions → Sync ZIVPN UDP accounts → Run workflow
   (secret DATABASE_URL déjà utilisé pour SocksIP UDP)
4) /start → ZIVPN

Règles:
- SSH (MTN/Orange…) : compte SSH bot + payload + SNI + message bot + beta
- UDP (Camtel, Moov, Vodafone/Vodacom) : comptes zivpn_udp_accounts
  udpauth = password du compte, udpserver = IP
- SlowDNS : non implémenté pour l’instant
- file.msg = message bot (/filemess)
