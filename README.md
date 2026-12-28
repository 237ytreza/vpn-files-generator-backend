# VPN Files Generator

Générateur à la demande de fichiers VPN (HA Tunnel Plus, Orange illimité, NPV Tunnel, …).

- **Site :** https://vpn-files-generator.hacker-pro.me/
- **Structure :** `backend/` (FastAPI) · `web/` (Vite/React) · `bot/` · `kmp/`
- **Déploiement Railway :** voir `docs/GUIDE-RAILWAY.md`

## Nouveau dépôt GitHub

```bash
unzip vpn-files-generator-github-complet.zip
cd vpn-app-complet
git init
git add .
git commit -m "Initial commit — VPN Files Generator"
# Créer le repo vide sur GitHub puis :
git branch -M main
git remote add origin https://github.com/VOTRE_USER/vpn-files-generator.git
git push -u origin main
```

## Railway (résumé)

1. Plugin Postgres  
2. Service API — root `backend` — start : `uvicorn server:app --host 0.0.0.0 --port $PORT`  
3. Service Web — root `web` — build : `npm ci && npm run build` — start : `npx serve -s dist -l $PORT`  
4. Variables : `backend/.env.example` et `web/.env.example`  
   - Front : `VITE_API_BASE_URL` = URL HTTPS de l’API Railway  

## Local

```bash
cd backend && pip install -r requirements.txt && cp .env.example .env
uvicorn server:app --reload --port 8000

cd web && cp .env.example .env && npm install && npm run dev
```

Formats prioritaires SEO : HA Tunnel → Orange illimité → NPV Tunnel.
