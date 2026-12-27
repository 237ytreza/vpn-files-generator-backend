# Rapport d’audit — vpnbot-v4-zeabur-supabase-free

## 1. Périmètre examiné

Archive extraite le 25 septembre 2026 : **84 fichiers**, environ **395 Ko**.

Lecture effectuée sur :

- toute l’application `app/` ;
- les 6 scripts de chiffrement/déchiffrement VPN ;
- l’utilitaire de création SSH ;
- les 8 fichiers JSON de paramètres ;
- les templates VPN et fichiers d’assets ;
- les tests ;
- les fichiers de déploiement et d’environnement ;
- le cahier des charges complet en trois parties.

Aucune modification du projet utilisateur n’a été faite. Les éventuels fichiers temporaires de compilation/test ont été créés uniquement dans l’espace de travail d’extraction.

## 2. Résumé exécutif

Le projet possède un **socle fonctionnel intéressant** : architecture async, SQLAlchemy 2, codecs externes isolés, génération atomique, chiffrement Fernet des comptes SSH en base, quotas, scheduler et healthcheck.

Cependant, l’archive n’est pas encore un bot Telegram complet conforme au cahier des charges. Elle ressemble davantage à un **MVP backend de génération NetMod/DarkTunnel avec un squelette Telegram**, plus une documentation de cible.

### Blocages de production

1. **Le runtime Telegram ne démarre pas** : `FSInputFile` est importé depuis `telegram`, mais ce symbole n’existe pas dans `python-telegram-bot==21.0.1`. Il faut utiliser l’API correcte de la version choisie.
2. **`msgpack` est importé par DarkTunnel mais absent de `config/requirements.txt`**. Une installation propre échoue donc lors du round-trip DarkTunnel.
3. **Le template EHI chiffré attendu est absent** : `data/templates/template.ehi` n’existe pas. Le fichier fourni `http injector final/template-ehi.json` est un JSON décodé, alors que `EHICodec.decrypt()` attend un fichier EHI binaire/chiffré.
4. **`SSH_DB_KEY` est obligatoire au démarrage**, alors que l’exemple `.env` le laisse vide. Sans cette variable Fernet valide, `build_services()` échoue.
5. **La configuration `.env.example` contient `DATABASE_URL=sqlite:///...`**, mais le code async attend `sqlite+aiosqlite:///...`. Copier l’exemple tel quel peut casser l’initialisation SQLAlchemy.

## 3. Ce qui fonctionne réellement

### Code et architecture

- `Settings` charge les variables d’environnement et crée les répertoires runtime.
- `Base`, les modèles SQLAlchemy et la session async sont présents.
- Conversion des URLs PostgreSQL `postgres://` et `postgresql://` vers `asyncpg` présente.
- Registre de codecs avec résolution insensible à la casse et détection de doublons.
- Adapters externes séparés pour EHI, DarkTunnel et NetMod.
- Génération via fichier temporaire, remplacement atomique, SHA-256 et vérification round-trip.
- Quota quotidien et historique succès/échec présents.
- Pool SSH chiffré en base avec Fernet, sélection par utilisation/région et provisionnement séquentiel.
- Scheduler de générations périodiques présent.
- Endpoint `GET /health` présent.
- Les validateurs d’assets et de paramètres passent.

### Validation exécutée

```text
python3 scripts/validate_params.py  -> VALIDATION OK: 8 fichiers JSON contrôlés
python3 scripts/validate_assets.py  -> ASSETS OK: 16 fichiers requis présents
PYTHONPATH=. pytest -q              -> 14 passed
python3 -m compileall -q -f .       -> OK
```

Le résultat `14 passed` a été obtenu après installation locale de `msgpack`, qui n’est pas déclaré dans les requirements du projet. Le test DarkTunnel échoue sinon avec `ModuleNotFoundError: No module named 'msgpack'`.

Les tests couvrent surtout les services et les codecs NetMod/DarkTunnel. Ils ne couvrent pas le démarrage Telegram réel, le WebApp, l’authentification, le footer, l’i18n, les backups ou un round-trip EHI réel.

## 4. Écarts majeurs par rapport au cahier des charges

### 4.1 Panel WebApp absent

Le cahier des charges prévoit Telegram WebApp, double authentification `initData` + login bcrypt, rôles, routes API, édition des JSON, plugins, utilisateurs, backups et audit.

Le code livré contient uniquement :

```python
app = FastAPI(title="VPN Bot")
@app.get("/health")
async def health():
    return {"status": "ok"}
```

Il n’existe pas de WebApp, de templates, de routes d’administration, de validation Telegram `initData`, de sessions, de bcrypt utilisé pour le panel, de rôles ni de CSRF.

### 4.2 Bot Telegram réduit

Présent : `/start`, `/stats`, `/users`, `/ssh`, `/panel`, commandes de texte et scheduler.

Absent par rapport au cahier des charges : `/gen`, `/myconfig`, `/status`, `/help`, `/admin`, `/broadcast`, `/addgroup`, `/delgroup`, `/ban`, `/unban`, `/setquota`, `/setexpiry`, flux multi-étapes, boutons inline et bouton régénérer.

Le flux actuel affiche trois boutons, puis génère directement à partir d’un type VPN. Il ne demande ni payload, ni SNI, ni message, ni durée, ni compte SSH à l’utilisateur.

### 4.3 Les paramètres JSON sont presque entièrement déconnectés

Les fichiers `params/payloads-admin.json`, `sni-admin.json`, `configmessage-admin.json`, `contacts-admin.json`, `group-links-admin.json`, `footer-template.json` et `durees-admin.json` sont validés mais ne sont pas chargés par le runtime de génération.

Conséquence : les 105 payloads, 90 SNI, 13 messages, contacts, liens, footer et durées ne pilotent pas les fichiers générés. `GenerationFields` reçoit en pratique des valeurs vides pour payload/SNI/message.

### 4.4 Footer non implémenté

Le cahier des charges exige la concaténation contacts + groupes dans EHI, DarkTunnel et NetMod. Aucun `footer_builder.py` ni service équivalent n’existe ; les données footer ne sont jamais injectées.

### 4.5 Expiration partiellement implémentée

Le défaut de 2 jours est calculé dans le handler et dans le scheduler, mais les durées JSON ne sont pas utilisées. Les admins ne peuvent pas modifier le défaut via commande ou WebApp.

### 4.6 Quota et utilisateurs incomplets

- Le quota est consommé avant génération, puis restauré implicitement par rollback en cas d’erreur : ce point est correct.
- Les admins ne sont pas exemptés du quota, malgré le cahier des charges.
- `User.is_banned` existe mais n’est jamais vérifié dans le handler de génération.
- Aucun `/ban`, `/unban`, `/setquota` ou gestion individuelle n’est présent.
- Le username d’un utilisateur existant n’est pas actualisé.

### 4.7 Comptes SSH manuels non importés

`params/ssh-account.json` contient deux comptes, mais l’application ne le lit pas pour alimenter `ssh_accounts` en base. Le service utilise uniquement la base SQL.

Le provisioning automatique est exécuté par une boucle à la prochaine échéance de renouvellement, pas au démarrage. Un nouveau déploiement peut donc n’avoir aucun compte disponible jusqu’au prochain cycle.

Le cahier des charges prévoyait un module `app/services/ssh_creator/` multi-provider ; le projet utilise à la place un sous-processus vers `create-ssh-account.py`, ce qui est une adaptation simple mais pas l’architecture documentée.

### 4.8 Robustesse insuffisante

Les deux boucles de fond dans `app/main.py` attrapent `Exception` et font `pass`. Une panne répétée devient silencieuse et aucune alerte/log structuré n’est produit.

Il n’y a pas de retry Telegram/Selenium avec backoff, pas de logging rotatif, pas de masquage centralisé des secrets, pas de nettoyage TTL général, pas de backups automatiques ni de métriques.

Le scheduler peut aussi exécuter deux fois une tâche si plusieurs instances tournent en parallèle : aucune réservation/ligne verrouillée n’est mise en place avant l’exécution.

## 5. Analyse des codecs et formats

### EHI

- Le décodeur et le chiffreur sont présents.
- Les constantes crypto et la logique de préservation du bundle sont dans les scripts protégés.
- Le wrapper utilise un fichier source `.ehi` réel et produit un bundle JSON temporaire.
- Aucun fichier EHI chiffré de référence n’est fourni dans l’archive.
- Le test automatisé EHI n’existe pas.

### DarkTunnel

- Le round-trip automatisé fonctionne avec les assets fournis après installation de `msgpack`.
- Les wrappers `__bytes_utf8__` et `__bytes_hex__` sont préservés.
- Le mapping protège bien `Password` et `ConnectedMessage` dans le test.
- Les clés AES/IV sont codées en dur dans les scripts, ce qui est acceptable uniquement si ces scripts sont strictement considérés comme codec propriétaire immuable.
- Le code expose `extension = ".txt"`, alors que le cahier des charges demande `.dark`.

### NetMod

- Le round-trip et la conservation du header `#NM-META` fonctionnent dans les tests.
- Le template chiffré fourni ne contient pas lui-même le header ; le déchiffreur le reconstruit avec ses métadonnées.
- L’expiration est formatée en `dd/mm/YYYY`, avec zéro initial, alors que le cahier des charges demande `J/M/AAAA` sans zéro initial.
- Le `Host` reçoit un retour à la ligne, ce qui est conforme au comportement attendu du template.

## 6. Sécurité

### Secrets effectivement présents dans l’archive

Le fichier `params/ssh-account.json` contient des usernames, hôtes et mots de passe SSH en clair. Le template EHI décodé contient également des identifiants SSH. Les paramètres DarkTunnel décodés contiennent aussi des credentials de test.

Le `.gitignore` protège `data/ssh-account.json`, mais **pas `params/ssh-account.json`**. Si ce dépôt est publié, ces credentials doivent être considérés comme compromis et révoqués/rotatés.

Le script `create-ssh-account.py` possède une valeur par défaut de mot de passe fournisseur (`12341234`). Le mode CLI peut également afficher `admin_json`, qui contient le mot de passe SSH, dans la sortie JSON standard.

### Protection présente mais incomplète

- Les comptes générés en base sont chiffrés avec Fernet.
- Les secrets d’environnement ne sont pas dans `.env` réel dans l’archive.
- Il n’existe toutefois aucune rotation, aucun contrôle de permissions, aucun audit et aucune authentification WebApp.
- Le code injecte des messages HTML venant des paramètres sans couche d’échappement dédiée ; l’absence du WebApp réduit actuellement la surface mais ne règle pas le problème de conception.

## 7. Problèmes de packaging et déploiement

- `config/requirements.txt` doit au minimum déclarer `msgpack`.
- Le code et la documentation ne sont pas alignés sur l’API Telegram utilisée (`FSInputFile`).
- Le `DATABASE_URL` SQLite de `.env.example` doit être `sqlite+aiosqlite:///./data/bot.db`.
- Le package ne fournit ni Dockerfile ni docker-compose malgré les livrables annoncés par le cahier des charges.
- La documentation Koyeb indique `python -m app.main`, tandis que Zeabur utilise `python main.py`; les deux chemins sont valides dans le code, mais aucun ne résout les blocages de dépendance/configuration.
- Le port HTTP est correctement lu via `PORT`, mais l’API ne sert qu’un healthcheck.

## 8. Priorités recommandées

### P0 — rendre le bot démarrable

1. Corriger l’import/envoi de fichiers Telegram pour `python-telegram-bot==21.0.1`.
2. Ajouter `msgpack` aux dépendances.
3. Fournir un vrai fichier EHI chiffré à `data/templates/template.ehi` ou adapter explicitement le codec au template JSON fourni.
4. Corriger l’exemple SQLite async.
5. Décider si `SSH_DB_KEY` est obligatoire en production et documenter/générer une clé Fernet.
6. Révoquer et remplacer tous les credentials SSH présents dans les assets de test avant publication.

### P1 — rendre la génération conforme

1. Charger les JSON de paramètres.
2. Implémenter le choix payload/SNI/message/durée/SSH.
3. Implémenter le footer multi-format.
4. Corriger les extensions et formats d’expiration selon la spécification.
5. Importer les comptes manuels dans la base ou supprimer clairement ce chemin de configuration.
6. Ajouter `/gen`, `/status`, `/help`, `/myconfig` et le contrôle ban/quota admin.

### P1 — sécurité et exploitation

1. Implémenter le WebApp ou retirer les promesses WebApp de la documentation.
2. Ajouter logs structurés avec masquage, retry, alertes et gestion d’erreurs globale.
3. Ajouter verrouillage de scheduler multi-instance.
4. Ajouter nettoyage des fichiers générés et backups si les données sont conservées.
5. Ajouter tests EHI, footer, auth, WebApp, sécurité et intégration Telegram simulée.

### P2 — alignement documentaire

Mettre à jour README, cahier des charges et guides pour distinguer clairement :

- fonctionnalités livrées ;
- fonctionnalités prévues mais absentes ;
- assets indispensables à fournir séparément ;
- mode local, Render, Koyeb et Zeabur.

## 9. Verdict

**Verdict : prototype technique partiellement fonctionnel, non prêt pour production.**

Le cœur de génération NetMod/DarkTunnel est suffisamment structuré pour servir de base, et les tests existants passent après correction de l’environnement. En revanche, le démarrage Telegram est bloqué, EHI n’est pas testable avec l’archive actuelle, le WebApp promis n’existe pas, et les paramètres métier ne sont pas branchés à la génération. Une mise en production immédiate exposerait en plus les credentials SSH d’exemple et n’offrirait pas les contrôles d’administration annoncés.
