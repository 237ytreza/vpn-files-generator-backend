# Déploiement Vercel + Supabase + Telegram Webhook

## Ce qui change

Le bot ne fait plus de long polling sur Vercel. Telegram appelle cette URL à chaque message :

```
https://votre-projet.vercel.app/telegram/webhook
```

Vercel traite la requête, appelle Supabase, répond à Telegram, puis la fonction peut s’arrêter.

## Limites à connaître

Le plan Hobby est gratuit, mais il n’est pas sans limites :

- une fonction peut durer au maximum 300 secondes selon les limites Vercel actuelles ;

- les déploiements et les journaux ont des quotas ;

- une fonction Serverless n’est pas un processus permanent ;

- la génération doit terminer dans la durée maximale de la requête.

Le bot ne doit donc jamais utiliser Selenium. Selenium reste dans GitHub Actions.

## Variables Vercel

Dans **Project Settings → Environment Variables**, ajouter :

```
TELEGRAM_BOT_TOKEN=...
TELEGRAM_WEBHOOK_SECRET=secret_long_aleatoire
CRON_SECRET=autre_secret_long_aleatoire
WEBHOOK_MAX_BODY_BYTES=65536
ADMIN_IDS=...
DATABASE_URL=postgresql_session_pooler_supabase
SSH_DB_KEY=cle_fernet
PARAMS_DIR=./params
OUTPUT_DIR=./data/generated
```

Ne jamais ajouter `SUPABASE_SERVICE_ROLE_KEY` à Vercel.

`CRON_SECRET` est utilisé par Vercel Cron pour authentifier l’endpoint interne
`/internal/cron/scheduler`. Ne le mettez jamais dans le dépôt. Le fichier
`vercel.json` le déclenche périodiquement ; les tâches échues sont lues dans
`scheduled_jobs` et exécutées sans processus permanent.

## Déploiement

1. Pousser le projet sur GitHub.

1. Dans Vercel, cliquer **Add New → Project**.

1. Importer le dépôt GitHub.

1. Ne pas choisir de serveur ou de cluster.

1. Laisser Vercel détecter `vercel.json` et `api/index.py`.

1. Ajouter les variables d’environnement.

1. Cliquer **Deploy**.

1. Tester :

```
https://votre-projet.vercel.app/health
```

Réponse attendue :

```json
{"status":"ok"}
```

Pour tester manuellement le scheduler (depuis un terminal, sans publier le
secret dans une capture ) :

```bash
curl -X POST "https://votre-projet.vercel.app/internal/cron/scheduler" \
  -H "Authorization: Bearer VOTRE_CRON_SECRET"
```

## Configurer Telegram

Depuis un ordinateur où Python est installé :

```bash
VERCEL_URL=votre-projet.vercel.app \
TELEGRAM_BOT_TOKEN='votre_token' \
TELEGRAM_WEBHOOK_SECRET='le_meme_secret_que_vercel' \
python scripts/set_telegram_webhook.py
```

Telegram enverra ensuite chaque mise à jour à `/telegram/webhook`.

Pour vérifier le webhook :

```
https://api.telegram.org/botTOKEN/getWebhookInfo
```

Ne publiez jamais le token dans un dépôt ou une capture d’écran.

## Parcours multi-étapes

Les états du parcours `/gen` sont sauvegardés dans `users.conversation_state`. C’est nécessaire car une fonction Serverless peut être recréée entre deux messages.

Exemple :

```
Message 1 : choix VPN  → Supabase sauvegarde vpn_type
Message 2 : pays       → Supabase sauvegarde country
Message 3 : réseau     → Supabase sauvegarde network
Message final            → génération, compteur, puis état vidé
```

Exécuter `scripts/migrate_v2.sql` si la table `users` existait déjà avant cette version.

## Test final débutant

```
1. Ouvrir /health.
2. Envoyer /start au bot.
3. Choisir le VPN.
4. Choisir le pays et le réseau.
5. Vérifier que le fichier est reçu.
6. Vérifier use_count dans Supabase.
7. Vérifier une ligne success dans generations.
```

Si Telegram affiche une erreur webhook, consulter `getWebhookInfo` et les logs Vercel.
