# Architecture V1 — Vercel webhook, Supabase et worker Selenium

## Flux général

```text
Utilisateur Telegram
        │ webhook HTTPS
        ▼
Vercel Function FastAPI (api/index.py)
        ├── traite la mise à jour Telegram
        ├── lit/écrit Supabase PostgreSQL
        ├── déchiffre temporairement le SSH
        └── génère puis envoie le fichier VPN

GitHub Actions (manuel ou tous les 3 jours)
        ├── Ubuntu + Chrome headless
        ├── create-ssh-account.py
        ├── chiffrement Fernet
        └── insertion dans Supabase
```

## Règle de séparation

Vercel ne fait jamais de long polling et ne lance jamais Selenium. Le worker GitHub Actions est le seul composant qui utilise Chrome. Il lit uniquement `config/ssh-targets.json`; aucune liste d’URLs n’est nécessaire dans les secrets.

Supabase conserve les utilisateurs, quotas, historiques et comptes SSH. Les mots de passe SSH sont stockés dans `password_encrypted`; `use_count` et les métadonnées restent requêtables.

L’état du parcours multi-étapes est sauvegardé dans `users.conversation_state`, car une fonction Serverless peut être recréée entre deux messages.

## Vercel

Entrée : `api/index.py`.

Routes principales :

- `GET /health`
- `POST /telegram/webhook`

Le webhook doit terminer avant la limite de durée de la fonction. Le bot ne doit contenir aucune tâche permanente.

## Worker

Le workflow `.github/workflows/provision-ssh.yml` s’exécute tous les trois jours à 02:17 UTC ou manuellement. Il utilise les secrets GitHub suivants :

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SSH_DB_KEY`
- `SSH_PROVIDER_PASSWORD`
- `config/ssh-targets.json` est lu directement par le worker ; il contient l’URL, le pays et la région de chaque cible.

`SUPABASE_SERVICE_ROLE_KEY` ne doit jamais être ajoutée à Vercel.

## Initialisation

1. Exécuter `scripts/supabase_schema.sql` dans Supabase.
2. Exécuter `scripts/migrate_v2.sql` pour une base existante.
3. Déployer Vercel.
4. Configurer Telegram avec `scripts/set_telegram_webhook.py`.
5. Lancer le worker manuellement.
6. Tester `/health`, `/start`, `/gen` et `use_count`.

Les six codecs VPN d’origine restent inchangés.
