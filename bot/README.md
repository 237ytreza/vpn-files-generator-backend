# Bot Telegram de génération de fichiers VPN

Cette archive contient les paramètres, templates et codecs de référence du projet. Les six scripts de chiffrement et de déchiffrement sont des fichiers protégés : leur contenu doit rester inchangé.

## Corrections appliquées

- Le fichier `configmessage.-admin.json` a été renommé en `configmessage-admin.json`.
- Deux validateurs ont été ajoutés dans `scripts/`.
- Un `.gitignore` racine protège les secrets, bases locales, logs, comptes SSH et bundles de référence.
- Les assets sont vérifiables sans exécuter ni modifier les codecs.

## Validation

Depuis ce dossier :

```bash
python3 scripts/validate_params.py
python3 scripts/validate_assets.py
```

Les validateurs ne montrent jamais les valeurs des credentials.

## Maintien en ligne avec UptimeRobot

Le serveur HTTP expose une route publique légère, indépendante de Telegram et
de la base de données :

```text
GET /health
→ 200 {"status":"ok"}
```

Après le déploiement Zeabur, créer dans UptimeRobot un monitor de type
`HTTP(s)` avec :

1. **URL** : `https://<votre-service-zeabur>/health` ;
2. **intervalle** : 5 minutes ;
3. **méthode** : GET ;
4. **alerte** : votre adresse e-mail.

Cette route ne déclenche aucune génération, aucun accès SSH et aucune requête
à Supabase. Le ping est donc peu coûteux et ne consomme pas de crédits Manus.

## Fichiers crypto protégés

Les fichiers suivants ne doivent pas être édités par le bot de génération :

- `http injector final/decrypt-ehi-final.py`
- `http injector final/encrypt-final-ehi.py`
- `dark tunnel final/dechiffrer-darktunnel-final.py`
- `dark tunnel final/chiffrer-darktunnel-final.py`
- `netmod final/dechiffrer-netmod.py`
- `netmod final/chiffrer-netmod.py`

Le futur service d’intégration devra les appeler via une couche d’adaptation externe.

## Données sensibles

Les fichiers de paramètres peuvent contenir des identifiants de test. Ne pas les publier tels quels. Les secrets de production doivent être fournis via `.env`, un gestionnaire de secrets ou une base protégée.
