# Guide de déploiement Vercel — pas à pas (API + Site web)

Ce guide déploie **deux projets Vercel séparés** :
1. **Backend** (FastAPI) depuis `backend/`
2. **Site web** (TanStack Start) depuis `web/`

L’app Android (`kmp/`) pointe vers la **même URL API** que le site (`VITE_API_BASE_URL` = `BuildConfig.API_BASE_URL`).

---

## Prérequis

- Compte [Vercel](https://vercel.com) + CLI optionnelle (`npm i -g vercel`)
- Compte [Supabase](https://supabase.com) (PostgreSQL) — **la même base que le bot Telegram** si vous en avez un
- Compte [Brevo](https://sendgrid.com) (codes e-mail de vérification) — optionnel mais recommandé
- Node.js 22+ et Bun pour builder le site en local si besoin
- Les sources du ZIP : `vpn-app-complet/`

---

## Étape 1 — Préparer Supabase (DATABASE_URL)

1. Créez un projet Supabase (ou réutilisez celui du bot).
2. **Project Settings → Database → Connection string → Session mode (pooler)**.
3. Copiez l’URI `postgresql://postgres.XXXX:MOT_DE_PASSE@...pooler.supabase.com:5432/postgres`.
4. Dans le SQL Editor, exécutez dans l’ordre si ce n’est pas déjà fait :
   - schéma app existant (`backend/db_schema_app.sql` si présent)
   - `backend/sql/diamonds.sql`
   - `backend/sql/002_orange2_tables.sql`

> Utilisez le **pooler Session** (port 5432 ou 6543 selon l’UI Supabase). Évitez la connexion directe pour les fonctions serverless Vercel.

---

## Étape 2 — Générer les secrets

| Secret | Comment le créer |
|--------|------------------|
| `JWT_SECRET` | Chaîne aléatoire ≥ 32 caractères. Ex. PowerShell : `[Convert]::ToBase64String((1..48\|%{Get-Random -Max 256}) -as [byte[]])` |
| `SSH_DB_KEY` | **Exactement** la même clé Fernet que le bot (`SSH_DB_KEY` du bot). Sans elle, les mots de passe SSH chiffrés ne se déchiffrent pas. |
| `BREVO_API_KEY` | Brevo → API Keys → Create (Full Access ou Mail Send). |
| `BREVO_FROM_EMAIL` | Adresse vérifiée dans Brevo (Single Sender ou domaine authentifié). |

---

## Étape 3 — Déployer l’API (projet Vercel « backend »)

### 3.1 Créer le projet
1. Vercel → **Add New… → Project**.
2. Importez le dépôt Git (ou uploadez uniquement le dossier `backend/`).
3. **Root Directory** = `backend` (si le dépôt contient tout le monorepo).
4. Framework preset : **Other**.
5. Install / Build : laissez vide ou `pip install -r requirements.txt` si demandé ; le runtime Python Vercel installe `requirements.txt` automatiquement.
6. Deploy.

Le point d’entrée est `api/index.py` + `vercel.json` (include `app`, `codecs`, `templates`).

### 3.2 Variables d’environnement du projet API

Dans **Settings → Environment Variables**, ajoutez pour Production (et Preview si besoin) :

| Variable | Obligatoire | Valeur / exemple | Rôle |
|----------|-------------|------------------|------|
| `DATABASE_URL` | Oui | URI Supabase Session pooler | PostgreSQL |
| `JWT_SECRET` | Oui | chaîne aléatoire longue | Signature des tokens |
| `JWT_ALGORITHM` | Non | `HS256` | Algo JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Non | `15` | Durée access token |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Non | `7` | Durée refresh token |
| `EMAIL_CODE_EXPIRE_MINUTES` | Non | `10` | Code vérif e-mail |
| `PASSWORD_RESET_EXPIRE_MINUTES` | Non | `15` | Reset mdp |
| `BREVO_API_KEY` | Fortement recommandé | `xkeysib-…` | Envoi des e-mails |
| `BREVO_FROM_EMAIL` | Si e-mail activé | `noreply@votredomaine.com` | Expéditeur vérifié Brevo |
| `BREVO_FROM_NAME` | Non | `VPN Files Generator` | Nom affiché |
| `ADMIN_EMAILS` | Oui | `admin@votredomaine.com` | Comptes admin (virgules) |
| `CORS_ORIGINS` | Oui | `https://votre-site.vercel.app,http://localhost:3000` | Origines autorisées du site |
| `SSH_DB_KEY` | Oui (prod SSH) | même Fernet que le bot | Déchiffrement SSH |
| `DEFAULT_DAILY_QUOTA` | Non | `1` | Quota free |
| `PREMIUM_DAILY_QUOTA` | Non | `10` | Quota premium |
| `OUTPUT_DIR` | Oui sur Vercel | `/tmp/output` | Seul dossier writable |
| `STORAGE_DAYS` | Non | `7` | Rétention logique |

**Ne mettez jamais** `JWT_SECRET`, `DATABASE_URL`, `SSH_DB_KEY` ou `BREVO_API_KEY` dans le projet Web (`VITE_*`).

### 3.3 Vérifier l’API
Après déploiement :
```text
GET https://VOTRE-API.vercel.app/health
→ {"status":"ok"}
```
Notez l’URL : c’est `VITE_API_BASE_URL` / `API_BASE_URL` Android (sans `/api/v1`, sans `/` final).

---

## Étape 4 — Déployer le site (projet Vercel « web »)

### 4.1 Créer le projet
1. **Nouveau projet Vercel** (séparé de l’API).
2. Root Directory = `web`.
3. Framework : **Other**.
4. **Install Command** : `bun install --frozen-lockfile`  
   (ou `npm install` si pas de Bun sur Vercel — dans ce cas ajoutez Bun via [vercel-bun](https://github.com/oven-sh/vercel-bun) ou utilisez `npm`).
5. **Build Command** : `bun run build` (ou `npm run build`).
6. Ne forcez **pas** un Output Directory statique : Nitro produit la Build Output API Vercel quand `DEPLOY_TARGET=vercel`.

### 4.2 Variables du projet Web (toutes publiques dans le navigateur)

| Variable | Obligatoire | Exemple | Notes |
|----------|-------------|---------|--------|
| `VITE_API_BASE_URL` | Oui | `https://vpn-files-generator-backend.vercel.app` | Même URL que l’API, **sans** `/api/v1`, **sans** slash final |
| `VITE_SITE_URL` | Oui | `https://votre-site.vercel.app` | Domaine public final HTTPS, sans chemin ni slash final — SEO / canonical / sitemap |
| `DEPLOY_TARGET` | Oui | `vercel` | Active le preset Nitro Vercel |
| `VITE_PREMIUM_URL` | Non | `https://t.me/votre_support` | Lien contact / achat Premium |

Après chaque changement de `VITE_*`, **redéployez** (elles sont injectées à la compilation).

### 4.3 Mettre à jour CORS côté API
Dès que le site a son URL définitive, éditez sur le projet **API** :
```text
CORS_ORIGINS=https://votre-site.vercel.app,https://www.votre-domaine.com
```
Puis redéployez l’API.

### 4.4 Sitemap / robots
En local (optionnel) :
```bash
cd web
export VITE_SITE_URL=https://votre-site.vercel.app
node scripts/generate-sitemap.mjs
```
Committez `public/sitemap.xml` et `public/robots.txt` si générés, ou régénérez en CI.

---

## Étape 5 — Aligner l’app Android (KMP)

1. Ouvrez `kmp/androidApp/build.gradle.kts`.
2. Réglez :
```kotlin
buildConfigField("String", "API_BASE_URL", "\"https://VOTRE-API.vercel.app\"")
```
   → **identique** à `VITE_API_BASE_URL`.
3. Compilez :
```bash
cd kmp
./gradlew :androidApp:assembleRelease
```
4. L’app utilise les mêmes endpoints que le site : auth, génération, quota (diamants/étoiles), roue, Orange 2.

---

## Étape 6 — Premier compte admin

1. Inscrivez-vous sur le site avec l’e-mail listé dans `ADMIN_EMAILS`.
2. Validez l’e-mail (code Brevo).
3. Reconnectez-vous : `is_admin` est dérivé de `ADMIN_EMAILS`.
4. Admin web : `/admin` (EN) ou `/fr/admin`.
5. Remplissez payloads, SNI, configs Orange, comptes Orange 2, réglages récompenses (étoiles / diamants / roue).

---

## Étape 7 — Checklist de validation

- [ ] `GET /health` API → ok  
- [ ] Inscription + e-mail de vérification  
- [ ] Login site + login Android (même compte)  
- [ ] Génération d’un fichier (HAT / NetMod…)  
- [ ] Quota et solde ◆ / ★ visibles  
- [ ] Roue (tour gratuit / bonus)  
- [ ] CORS : pas d’erreur navigateur  
- [ ] Canonical / title SEO sur `/` et `/fr`  
- [ ] `ADMIN_EMAILS` ouvre `/admin`

---

## Erreurs fréquentes

| Symptôme | Cause probable | Correctif |
|----------|----------------|-----------|
| CORS blocked | `CORS_ORIGINS` sans l’URL exacte du site | Ajouter l’origine HTTPS et redéployer l’API |
| 500 sur login | `DATABASE_URL` ou migrations manquantes | Vérifier pooler + SQL |
| E-mails absents | Brevo non configuré / FROM non vérifié | Renseigner clés + vérifier sender |
| Génération SSH échoue | `SSH_DB_KEY` différente du bot | Copier la clé Fernet exacte |
| Site appelle mauvais host | `VITE_API_BASE_URL` faux ou slash final | Corriger et **rebuild** le site |
| Android ne joint pas l’API | `API_BASE_URL` ≠ API déployée | Même URL que le web dans `build.gradle.kts` |

---

## Architecture rappel

```text
[ Navigateur / App Android ]
        │  HTTPS + JWT
        ▼
[ Vercel Web  ·  web/  ·  VITE_API_BASE_URL ]
        │
        ▼
[ Vercel API  ·  backend/  ·  FastAPI ]
        │
        ▼
[ Supabase PostgreSQL  ·  même base que le bot ]
```

Fichiers utiles :
- `backend/.env.example` — modèle des secrets API  
- `backend/vercel.json` — include codecs/templates  
- `DEPLOIEMENT.md` — notes historiques de livraison  
- `BOT_FEATURES_SYNC.md` — parité bot / app  
