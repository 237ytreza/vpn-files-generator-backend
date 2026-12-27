# Déploiement VPN Files Generator sur Railway (à la place de Vercel)

Ce guide part de **zéro** : création du compte → API FastAPI → site web → domaine → variables d’environnement.

**Architecture cible Railway**

| Service Railway | Rôle | Runtime |
|-----------------|------|---------|
| `vpn-api` | Backend FastAPI | Python + Uvicorn |
| `vpn-web` | Front (build Vite) | Static **ou** Node selon SSR |
| `Postgres` (plugin) | Base de données | Géré par Railway |

Domaine public : `vpn-files-generator.hacker-pro.me` (DNS Namecheap → Railway).

---

## 1. Créer le compte Railway

1. Aller sur [https://railway.app](https://railway.app)
2. **Login with GitHub** (recommandé) — lie le compte au dépôt du projet.
3. Valider l’e-mail si demandé.
4. Choisir le plan :
   - **Hobby / Trial** : suffisant pour démarrer (quotas horaires / $ de crédit).
   - Surveiller l’usage (API + Postgres consomment du crédit).

5. Créer un **Project** vide :
   - Dashboard → **New Project** → **Empty Project**
   - Nom : `vpn-files-generator`

---

## 2. Préparer le dépôt GitHub

Structure monorepo recommandée :

```text
repo/
├── backend/          # FastAPI (server.py = app)
│   ├── server.py
│   ├── requirements.txt
│   ├── app/
│   ├── railway.toml  # optionnel
│   └── Dockerfile    # optionnel mais robuste
├── web/              # Vite / React
│   ├── package.json
│   ├── railway.toml
│   └── ...
└── README.md
```

Push le code sur GitHub (main).  
Si front et API sont dans **deux repos**, créer **deux services** Railway, chacun branché sur son repo.

---

## 3. Service API (FastAPI)

### 3.1 Créer le service

1. Dans le projet Railway → **+ New** → **GitHub Repo**
2. Sélectionner le dépôt
3. **Root Directory** : `backend` (si monorepo)
4. Railway détecte souvent Python ; sinon config manuelle ci-dessous

### 3.2 Commande de démarrage

**Start Command** (Settings → Deploy) :

```bash
uvicorn server:app --host 0.0.0.0 --port $PORT
```

Si l’app est `app.main:app` :

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

**Important :** toujours `$PORT` (Railway injecte le port). Ne pas fixer `8000` en dur en production.

### 3.3 Fichier `backend/railway.toml` (optionnel)

```toml
[build]
builder = "NIXPACKS"

[deploy]
startCommand = "uvicorn server:app --host 0.0.0.0 --port $PORT"
healthcheckPath = "/health"
healthcheckTimeout = 30
restartPolicyType = "ON_FAILURE"
```

### 3.4 Dockerfile backend (recommandé si Nixpacks échoue)

`backend/Dockerfile` :

```dockerfile
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Railway fournit $PORT
CMD uvicorn server:app --host 0.0.0.0 --port $PORT
```

Settings → Build → Builder = **Dockerfile** si vous utilisez ce fichier.

### 3.5 Postgres

1. Dans le projet → **+ New** → **Database** → **PostgreSQL**
2. Railway crée une variable `DATABASE_URL` (ou `POSTGRES_URL`)
3. **Lier** la base au service `vpn-api` :
   - Service API → **Variables** → **Add Reference** → variable de Postgres  
   - Ou copier `DATABASE_URL` dans les variables de l’API

Adapter le code si besoin : certaines stacks attendent `postgresql://` ; Railway donne parfois `postgres://` — SQLAlchemy 2 accepte en général les deux, sinon remplacer le schéma au démarrage.

### 3.6 Variables d’environnement (API)

Service `vpn-api` → **Variables** :

| Variable | Exemple / note |
|----------|----------------|
| `DATABASE_URL` | Référence Postgres Railway |
| `JWT_SECRET` / `SECRET_KEY` | Long secret aléatoire |
| `BREVO_API_KEY` | Clé Brevo |
| `BREVO_SENDER_EMAIL` | Adresse domaine authentifié |
| `FRONTEND_URL` | `https://vpn-files-generator.hacker-pro.me` |
| `CORS_ORIGINS` | `https://vpn-files-generator.hacker-pro.me` (et preview si besoin) |
| `ENVIRONMENT` | `production` |

**Ne pas** committer ces valeurs dans Git.

### 3.7 Domaine API

Settings → **Networking** → **Generate Domain**  
→ ex. `vpn-api-production-xxxx.up.railway.app`

Ou domaine custom : `api.vpn-files-generator.hacker-pro.me` (CNAME vers Railway).

Noter l’URL HTTPS publique : le front l’utilisera (`VITE_API_URL`).

### 3.8 Healthcheck

L’API expose déjà `/health`. Dans Railway :

- Healthcheck Path : `/health`

Premier déploiement : regarder les **Logs** (import manquant, mauvaise `DATABASE_URL`, etc.).

---

## 4. Service Web (front Vite)

### 4.1 Créer le service

1. **+ New** → même repo GitHub  
2. **Root Directory** : `web`  
3. Builder : Nixpacks (Node)

### 4.2 Build & start

**Cas A — site statique (SPA, pas de SSR serveur)**

Build Command :

```bash
npm ci && npm run build
```

Start Command (servir le dossier `dist`) :

```bash
npx serve -s dist -l $PORT
```

Ou image légère `static` / `caddy`. Ajouter `serve` en devDependency si besoin :

```bash
npm i -D serve
```

**Cas B — TanStack Start / Nitro SSR**

Build produit un serveur Node. Adapter selon le preset de build (pas `vercel`) :

```bash
npm ci && npm run build
node .output/server/index.mjs
```

(Le chemin exact dépend de la sortie Nitro/TanStack — vérifier après un `npm run build` local.)

Dans `vite.config`, **ne pas** forcer le preset Vercel sur Railway :

```ts
// Éviter DEPLOY_TARGET=vercel sur Railway
// Laisser le preset Node / default adapté au serveur long-running
```

### 4.3 `web/railway.toml` (SPA exemple)

```toml
[build]
builder = "NIXPACKS"
buildCommand = "npm ci && npm run build"

[deploy]
startCommand = "npx serve -s dist -l $PORT"
```

### 4.4 Variables front (build-time)

Les `VITE_*` sont **injectées au build** :

| Variable | Valeur |
|----------|--------|
| `VITE_API_URL` | `https://<url-api-railway>` (sans slash final) |
| `VITE_PREMIUM_URL` | optionnel |
| `VITE_LIVE_CHAT_ENABLED` | `true` / `false` |

Après changement de `VITE_API_URL` → **Redeploy** le service web (rebuild obligatoire).

### 4.5 Domaine du site

1. Service web → **Networking** → **Custom Domain**  
2. Ajouter `vpn-files-generator.hacker-pro.me`  
3. Railway affiche la cible CNAME (ex. `xxx.up.railway.app`)

**Namecheap** (DNS) :

| Type | Host | Value |
|------|------|--------|
| CNAME | `vpn-files-generator` | la cible fournie par Railway |
| (ou @ si domaine apex — souvent ALIAS / A selon Railway) |

Attendre la propagation DNS + certificat SSL Railway (quelques minutes à 1 h).

---

## 5. CORS & front ↔ API

Dans l’API, autoriser explicitement :

```text
https://vpn-files-generator.hacker-pro.me
```

Pas d’`*` avec `credentials: true`.

Le front appelle uniquement `VITE_API_URL` (URL Railway de l’API ou `api.` custom).

---

## 6. Migrations base de données

Après le premier deploy API + Postgres :

```bash
# En local, avec DATABASE_URL pointant vers Railway (public URL)
alembic upgrade head
```

Ou one-off sur Railway :

- Service API → **Settings** → éventuellement **Run Command** / shell one-shot  
- ou job temporaire avec la même image

Vérifier tables users, spins, colonnes stars/diamonds, etc.

---

## 7. Checklist post-déploiement

- [ ] `GET https://<api>/health` → `{"status":"ok"}`
- [ ] `GET https://vpn-files-generator.hacker-pro.me/` charge le site
- [ ] Inscription + **OTP Brevo** reçu
- [ ] Génération HA Tunnel + download
- [ ] Roue : 1 spin, quota respecté
- [ ] GSC : propriété = domaine ; resoumettre sitemap
- [ ] Demander réindexation home + pages format après bascule DNS

---

## 8. Passer de Vercel à Railway (sans interruption longue)

1. Déployer API + Web + Postgres sur Railway **en parallèle** de Vercel.  
2. Tester l’URL `*.up.railway.app`.  
3. Pointer le DNS du custom domain vers Railway.  
4. Mettre à jour `FRONTEND_URL` / CORS / `VITE_API_URL`.  
5. Quand tout est vert : désactiver ou archiver les projets Vercel (garder un export des env vars).  
6. Search Console : même propriété domaine ; surveiller crawl 48–72 h.

---

## 9. Différences Vercel → Railway (à retenir)

| Sujet | Vercel | Railway |
|-------|--------|---------|
| FastAPI | Serverless (froid, timeouts) | Processus Uvicorn permanent |
| Front | Edge / static / serverless | Static `serve` ou Node SSR |
| Env | Dashboard par projet | Variables par **service** |
| Postgres | Addon externe souvent | Plugin natif dans le projet |
| Domaine | Facile | CNAME + SSL automatique |
| Coût | Gratuit généreux front | Crédit / usage (surveiller) |
| `vercel.json` | Utile | **Ignoré** — utiliser `railway.toml` / Dockerfile |

Supprimer la dépendance au déploiement Vercel dans la doc interne ; garder `vercel.json` ne casse rien mais ne sert plus sur Railway.

---

## 10. Dépannage rapide

| Problème | Piste |
|----------|--------|
| API crash au boot | Logs : module manquant, `DATABASE_URL`, import `app` |
| 502 front | Start command / mauvais dossier `dist` |
| CORS | `FRONTEND_URL` + origins exacts HTTPS |
| OTP KO | Brevo + domaine authentifié (inchangé vs Vercel) |
| Build front sans API | `VITE_API_URL` manquante au **build** |
| Port | Toujours écouter `$PORT` |

---

## 11. Fichiers fournis dans ce pack

- `backend/railway.toml`
- `backend/Dockerfile`
- `web/railway.toml`
- `web/.env.example`
- `backend/.env.example`

Copier dans les dossiers `backend/` et `web/` du dépôt, commit, push, puis créer les services Railway comme ci-dessus.
