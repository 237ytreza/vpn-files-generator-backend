# Hébergement Render Free

Le projet est préparé pour un déploiement Render Free avec une base PostgreSQL externe au système de fichiers local.

## Décisions techniques

Le service accepte `DATABASE_URL` au format Render `postgres://...` ou `postgresql://...` et le convertit automatiquement en connexion asynchrone `asyncpg`. SQLite reste utilisé pour les tests locaux.

Les fichiers VPN générés sont des artefacts temporaires : ils doivent être envoyés immédiatement à Telegram puis supprimés. Ils ne doivent pas être considérés comme persistants sur Render.

Les quotas et l’historique des générations sont stockés en base, et non dans des fichiers locaux.

## Limites de l’offre gratuite

Render indique qu’un service Web gratuit est mis en veille après 15 minutes sans trafic entrant et que son système de fichiers est éphémère. Les modifications locales, notamment une base SQLite, sont perdues lors d’un redémarrage, d’une mise en veille ou d’un redéploiement.

Render indique également que le PostgreSQL gratuit est limité à 1 Go, sans sauvegardes intégrées, et expire 30 jours après sa création. Il convient donc au MVP et aux tests, pas à une conservation durable des données sans procédure d’export externe.

## Conséquences pour la suite

Le bot devra être lancé comme un service Web avec un endpoint de santé HTTP. Le traitement Telegram devra tolérer les réveils après mise en veille. Une procédure d’export de la base devra être prévue avant toute utilisation réelle prolongée.

Référence : [Render — Deploy for Free](https://render.com/docs/free).
