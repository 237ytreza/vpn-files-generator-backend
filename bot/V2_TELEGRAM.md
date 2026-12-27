# V2 — panneau Telegram et programmations

## Parcours utilisateur actuel

- `/start` → type VPN → pays → réseau → sélection automatique du payload, SNI, message et durée → génération.
- `/cancel` annule le parcours en cours.
- Les paramètres sont chargés depuis `params/`.
- Le compte SSH est choisi uniquement parmi les comptes provisionnés par Selenium et enregistrés en base.
- Pour cette version, les fonctions administrateur restent protégées par `ADMIN_IDS` Telegram ; le WebApp et l’authentification username/mot de passe sont différés.

## Priorité des comptes SSH

Les comptes sont valides 96 heures (`expires_at`). Pour chaque fichier, le bot sélectionne un compte actif selon :

1. nombre d'utilisations croissant ;
2. comptes les plus récemment créés ;
3. France ;
4. Europe ;
5. Amérique ;
6. autres régions.

## Panneau administrateur

Depuis Telegram, un administrateur utilise :

- `/panel` : aide du panneau ;
- `/set_description texte` : description et texte d'accueil ;
- `/set_contacts texte` : contacts et coordonnées ;
- `/set_links texte` : groupes, canaux et profils ;
- `/settings` : afficher les valeurs actuelles ;
- `/stats`, `/users`, `/ssh` : supervision.

## Programmation

Format :

```text
/schedule DATE_ISO INTERVALLE_HEURES TYPES CHATS NOMBRE [CAPTION]
```

Exemple :

```text
/schedule 2026-10-01T12:00 36 netmod -100123456789,123456789 1 Fichier VPN
```

- `DATE_ISO` : date et heure de première exécution ;
- `INTERVALLE_HEURES` : répétition, par exemple `6`, `12`, `24`, `36` ;
- `TYPES` : `ehi`, `darktunnel`, `netmod`, ou plusieurs séparés par virgule ;
- `CHATS` : IDs de groupes, canaux ou utilisateurs séparés par virgule ;
- `NOMBRE` : nombre de fichiers par exécution ;
- `CAPTION` : texte facultatif.

Commandes de gestion :

- `/schedules` : liste des programmations ;
- `/unschedule ID` : arrêter une programmation.

Le bot doit avoir été ajouté au groupe/canal et avoir le droit d'envoyer des documents. Un DM n'est possible qu'à un utilisateur ayant déjà démarré le bot.

## Base existante

Pour une base Supabase V1 déjà utilisée, exécuter `scripts/migrate_v2.sql` dans SQL Editor. Sur une base neuve, l'initialisation automatique crée les tables.
