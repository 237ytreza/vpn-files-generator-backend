# Alignement bot → app (snapshot 2026-12-12)

Source bot intégrée dans `bot/` (modules + docs). Fonctionnalités bot et statut app :

| Fonctionnalité bot | App web / API |
|--------------------|---------------|
| Génération HA / NetMod / Dark / SocksIP / ZIVPN / Orange classique | ✅ API `/vpn/generate` |
| **Orange 2** (pool serveurs, apps nm/dt/np, quotas plan) | ✅ API `/api/v1/orange2/*` + types catalogue |
| **NPV Tunnel (.npvt)** | ✅ catalogue ; fichier chiffré via bot/codecs |
| **HTTP Injector (.ehi)** | ✅ catalogue ; fichier chiffré via bot/codecs |
| Parrainage | ✅ API referral existante + bot `referrals.py` |
| Partage viral 1-clic (texte sans lien) | ✅ `viral.ts` + lien après génération |
| Diamants / étoiles / roue | ✅ API user + admin reward-config |
| Compte **DEV** (payloads/SNI/SSH privés, schedule canal) | Bot Telegram uniquement (`/dev`, scheduler) |
| Broadcast admin Telegram | Bot uniquement |
| Collecte Orange / renew workflows GitHub | Bot / CI uniquement |

## Migration :
- `backend/sql/002_orange2_tables.sql`
- `backend/sql/diamonds.sql`

## Note codecs
t
Les scripts protégés du bot (`http injector final/`, `npv tunnel final/`, `orange2 final/`) restent la source de vérité pour le chiffrement. L’API expose le catalogue et Orange2 (pool + réservation) ; la production binaire complète pour EHI/NPVT/Orange2 fichier se fait avec le runtime bot ou en branchant ces codecs côté serveur.
