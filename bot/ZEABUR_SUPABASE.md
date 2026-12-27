# Déploiement V1 — nouvelle cible Vercel + Supabase

Le déploiement V1 n’utilise plus Zeabur pour le bot Telegram. Le bot utilise maintenant une fonction FastAPI Serverless sur Vercel et reçoit les messages Telegram par webhook.

Consulter le guide complet :

- `VERCEL_SUPABASE.md`
- `ARCHITECTURE_V1.md`

Le worker Selenium reste dans GitHub Actions via `.github/workflows/provision-ssh.yml`.

Les secrets du bot Vercel sont :

```text
TELEGRAM_BOT_TOKEN
TELEGRAM_WEBHOOK_SECRET
ADMIN_IDS
DATABASE_URL
SSH_DB_KEY
```

La clé `SUPABASE_SERVICE_ROLE_KEY` reste exclusivement dans les secrets GitHub Actions du worker.
