# Hébergement débutant : Koyeb + Supabase

## Rôle de chaque service

- **GitHub** : conserve le code dans un dépôt privé.
- **Supabase** : conserve PostgreSQL, les utilisateurs, les quotas, les comptes SSH et les programmations.
- **Koyeb** : exécute le bot Telegram et son scheduler.

## 1. Supabase

1. Créer un projet Supabase.
2. Cliquer sur `Connect`.
3. Choisir `Session pooler`.
4. Choisir `URI`.
5. Copier l'URI PostgreSQL et remplacer `[YOUR-PASSWORD]` par le mot de passe de base.
6. Utiliser le port `5432` de la session pooler, pas le transaction pooler `6543`.

La valeur devient `DATABASE_URL` dans Koyeb. Ne jamais la publier dans GitHub.

## 2. GitHub

1. Créer un dépôt **privé**.
2. Envoyer le contenu du projet décompressé.
3. Ajouter le template EHI local dans `data/templates/template.ehi`.
4. Vérifier qu'aucun `.env`, token ou mot de passe n'est envoyé.

## 3. Koyeb

1. Créer un compte sur Koyeb.
2. `Create Web Service` → `GitHub`.
3. Installer l'application GitHub Koyeb uniquement pour le dépôt privé du bot.
4. Choisir la branche `main`.
5. Builder : `Buildpack`.
6. Build command :

```text
pip install -r requirements.txt
```

7. Run command :

```text
python -m app.main
```

8. Type : `Web Service`.
9. Région : `Frankfurt` si elle est disponible.
10. Exposer le port `8000` en HTTP.
11. Route : `/` ou `/health` pour le health check.
12. Instance : `Free` pour le premier test.

Koyeb fournit automatiquement `PORT`; le code écoute sur cette variable.

## 4. Variables Koyeb

Dans `Settings → Environment variables`, ajouter :

```text
TELEGRAM_BOT_TOKEN=token_de_BotFather
DATABASE_URL=uri_session_pooler_Supabase
ADMIN_IDS=id_telegram_admin
SSH_DB_KEY=cle_fernet
SSH_PROVIDER_PASSWORD=mot_de_passe_fournisseur
SSH_TARGETS_FILE=./config/ssh-targets.json
SSH_ACCOUNTS_PER_URL=3
SSH_MAX_ATTEMPTS_PER_ACCOUNT=3
SSH_RENEWAL_HOURS=72
SSH_ACCOUNT_LIFETIME_HOURS=96
SSH_RENEWAL_HOUR=2
SSH_RENEWAL_MINUTE=0
SSH_TIMEZONE=UTC
DEFAULT_DAILY_QUOTA=1
DEFAULT_EXPIRY_DAYS=2
SSH_ACCOUNT_MODE=http
```

`SSH_ACCOUNT_MODE=http` est recommandé sur la petite instance gratuite pour éviter de lancer Chromium. Si le site impose JavaScript et que le mode HTTP échoue, il faudra tester le mode navigateur sur une instance plus grande ou une image contenant Chromium.

## 5. Premier déploiement contrôlé

1. Déployer avec les variables.
2. Ouvrir l'URL Koyeb `/health`.
3. Vérifier `{"status":"ok"}`.
4. Envoyer `/start` au bot.
5. Tester une génération NetMod.
6. Vérifier `/stats` et `/ssh`.
7. Lire les logs Koyeb avant de tester le cycle complet.

## 6. Renouvellement SSH

- Durée fournisseur conservée : `96` heures.
- Nouveau cycle : toutes les `72` heures.
- Heure du cycle : `02:00 UTC`.
- Création : strictement séquentielle, un compte à la fois.
- Une erreur est enregistrée puis le slot suivant continue.

Koyeb Free peut arrêter l'instance après une heure sans trafic. Pour un scheduler garanti à 02:00 UTC, il faut une instance qui reste active ; sinon le cycle démarre au prochain réveil et le bot conserve les comptes encore valides.

## 7. Base déjà utilisée en V2

Exécuter `scripts/migrate_v2.sql` dans Supabase SQL Editor avant le premier lancement si les tables V2 n'existent pas encore.
