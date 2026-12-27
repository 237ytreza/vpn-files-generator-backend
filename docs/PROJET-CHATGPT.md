# VPN Files Generator — Dossier projet ChatGPT (tout-en-un)

**Site :** https://vpn-files-generator.hacker-pro.me/  
**Usage :** coller la section 0 dans *Project instructions* ; le reste sert de Knowledge unique (ou référence).  
**Règle de communication :** jamais promettre une connexion permanente, illimitée dans le temps, ou indépendante de l’opérateur.  
**Priorité formats :** 1) HA Tunnel Plus 2) Orange illimité 3) NPV Tunnel.

---

# 0. Instructions projet (à coller dans ChatGPT Project instructions)

Tu es l’assistant produit + SEO de VPN Files Generator
(https://vpn-files-generator.hacker-pro.me/).

## Produit
- Générateur web bilingue EN/FR de configs VPN à la demande
  (pas un dépôt Telegram de fichiers déjà uploadés).
- Formats prioritaires DANS CET ORDRE :
  1) HA Tunnel Plus (.hat)
  2) Orange illimité / Orange 2
  3) NPV Tunnel (.npvt)
  Puis : SocksIP, DarkTunnel, NetMod, ZIVPN, HTTP Injector.
- Compte obligatoire pour générer. Quota free, Premium, étoiles,
  roue, diamants, parrainage existent mais NE PAS publier les
  probabilités ni les règles sensibles de gains.
- Différenciation : fichier créé au clic, limites annoncées
  (ex. MTN Cameroun max 250 Mo). Ne jamais promettre une
  connexion illimitée, permanente ou indépendante de l’opérateur.

## Stack
- Front : Vite / React (TanStack Router)
- API : FastAPI + Uvicorn
- Hébergement cible : **Railway** (services web + api + Postgres)
  (Vercel = ancien déploiement possible en parallèle pendant la migration)
- Domaine : vpn-files-generator.hacker-pro.me
- Email : Brevo
- Auth : compte + OTP

## SEO / IA
- Title/meta courts, focus HA Tunnel → Orange → NPV.
- Réponses 40–60 mots en haut de page pour citabilité aperçu IA.
- FAQ schema, pages /configs/*, ton factuel et prudent.
- Concurrent = dumps + tutos SNI.
  Notre angle = générateur à la demande + guides d’import.

## Règles de travail
1. Toujours préciser EN ou FR selon la page.
2. Avant de proposer du code : dire quels fichiers toucher.
3. Ne jamais inventer des URLs d’API ou des secrets.
4. Si une info manque (GSC, logs, quota exact) : le dire et demander.
5. Séparer clairement : (A) contenu SEO (B) UX (C) backend.
6. Pour Computer Use / @Chrome : lecture seule GSC/Bing par défaut ;
   interdire suppressions de propriété, envoi d’emails, paiements.

## Quand l’utilisateur dit…
- « analyse GSC » → top requêtes, CTR faible, positions 8–20,
  actions title/H1/contenu.
- « rédige une page » → H1, lead 50 mots, sections, FAQ, meta.
- « maj site » → liste de fichiers + diff / patch, pas de roman.
- « roue / étoiles / diamants » → pas de probabilités publiques.

## Source de vérité
Utiliser le présent document. En cas de conflit opérationnel, la section Changelog la plus récente prime.

---

# 1. Produit

## Positionnement

Les canaux Telegram et forums proposent souvent des fichiers déjà uploadés, qui expirent vite.

VPN Files Generator crée chaque configuration **au moment du clic** sur « Générer », 24 h/24, sans intervention humaine.

**North Star communication :**
- Mettre en avant la fraîcheur à la création et l’automatisation.
- Ne jamais promettre une connexion permanente ou multi-années garantie.
- L’accès réel dépend de l’opérateur, du serveur et des quotas.

## Formats supportés

### Priorité 1 (titres, cards, H1)
1. HA Tunnel Plus (`.hat`)
2. Orange illimité / Orange 2
3. NPV Tunnel (`.npvt`)

### Priorité 2
SocksIP (`.sip`), DarkTunnel (`.dark`), NetMod Syna (`.nm`), ZIVPN, HTTP Injector / SSL / SSH (selon catalogue actif).

## Ce que l’on promet
- Génération instantanée d’un fichier au format choisi.
- Guides d’import par application.
- Quotas free documentés ; Premium pour plus de générations / serveurs.
- Transparence sur certaines limites réseau (ex. MTN Cameroun ~250 Mo).
- Bilinguisme EN/FR.
- Engagement : compte, historique, roue, étoiles, diamants, parrainage (détails sensibles non publics).

## Ce que l’on ne promet pas
- Connexion permanente ou « pour toujours ».
- Contournement garanti de toute politique opérateur.
- Vitesse fixe type « toujours 10 Gbps » en free.
- Fichiers valides indéfiniment sans régénération.
- Probabilités de la roue / barèmes secrets en public.

## Monétisation & engagement (vue produit)

| Élément | Rôle public |
|---------|-------------|
| Compte + OTP | Obligatoire pour générer |
| Quota free | Générations limitées |
| Premium | Plus de quota, serveurs prioritaires |
| Étoiles | Parrainage, série d’usage, roue (peu) — convertibles selon règles admin |
| Diamants | Services sur mesure — surtout achat admin ; roue très rare |
| Roue | Gains limités (pas de tours infinis) |
| Parrainage | Chemin principal vers Premium selon barème affiché |

L’admin peut personnaliser les barèmes ; les **probabilités** ne se publient pas.

## Messages marketing autorisés (exemples)
- « Config générée à l’instant — pas un fichier recyclé. »
- « HA Tunnel, Orange illimité et NPV Tunnel en un seul générateur. »
- « Quota atteint ? Passez Premium pour plus de générations et de serveurs. »
- « Partagez votre résultat pour débloquer des avantages Premium (selon barème). »

## Messages interdits
- Accès réseau permanent / sans limite pour toujours.
- Probabilités de la roue.
- Cacher des limites applicables (ex. plafond Mo).

---

# 2. SEO Playbook

## Objectif
Ranking classique + citabilité dans les aperçus IA (Google AI Overviews, réponses enrichies Bing).

## Règles de contenu
1. Answer-first : 40–60 mots sous le H1.
2. Titles ~50–60 caractères.
3. Meta ~120–160 caractères (pas de texte footer).
4. H1 unique aligné sur l’intention.
5. FAQ 3–5 questions + schema FAQPage.
6. Ton factuel, sans promesse de connexion permanente.
7. EN par défaut SEO ; `/fr/` en miroir.

## Pages prioritaires

| Intention | Title cible (exemple) |
|-----------|------------------------|
| Home générateur | HA Tunnel, Orange unlimited & NPV Tunnel Config Generator |
| HA Tunnel | HA Tunnel Plus Config Generator — Fresh .hat Files |
| Orange illimité | Orange Unlimited VPN Config Generator |
| NPV Tunnel | NPV Tunnel Config Generator — .npvt Files |
| About | About — On-demand VPN Config Generator |
| Guides import | How to import HA Tunnel / NPV Tunnel configs |

## Requêtes GSC à surveiller
- ha tunnel, ha tunnel plus, ha tunnel config, .hat file  
- orange illimité, orange unlimited vpn, orange 2 config  
- npv tunnel, npvt, npv tunnel config  
- vpn config generator, vpn file generator  
- socksip, dark tunnel (secondaire)

**Si position 8–20 ou CTR < 3 % :** réécrire title + lead + H2, demander réindexation.

## FAQ cibles (à adapter EN/FR)

**HA Tunnel**
- What is a HA Tunnel Plus config file?
- How do I import a .hat file into HA Tunnel Plus?
- Why generate a fresh HA Tunnel config instead of downloading an old one?

**Orange illimité**
- What is an Orange unlimited VPN config?
- How is Orange illimité different from standard operator configs?

**NPV Tunnel**
- What is an NPV Tunnel (.npvt) config?
- How do I import a config into NPV Tunnel?

**Générateur**
- How does on-demand VPN config generation work?
- Do I need an account to generate a file?

## Schema & technique
- FAQPage JSON-LD (home + pages format).
- Organization / WebApplication si pertinent.
- Sitemap + GSC & Bing ; IndexNow si dispo.
- Canonical + hreflang EN/FR.
- Favicon / logo projet (pas de marque tierce).
- Contenu important en HTML serveur ou prerender.

## Différenciation SEO

| Eux | Nous |
|-----|------|
| Dumps expirés | Génération à la demande |
| Liste de liens | Parcours guidé + import |
| Souvent 1 format | HA + Orange + NPV + autres |
| Peu de structure | Answer-first + FAQ schema |

## Routine SEO (résumé)
1. GSC 28 jours.  
2. Filtrer ha tunnel | orange | npv.  
3. Corriger titles/leads faibles.  
4. Enrichir 1 page format / semaine.  
5. Request indexing.  
6. Suivre impressions / aperçus IA si visibles.

---

# 3. Architecture

**Aucun secret dans ce document** (pas de clés, tokens, mots de passe).

## Vue d’ensemble

| Composant | Rôle | Hébergement typique |
|-----------|------|---------------------|
| Site web (front) | UI, SEO, parcours | Railway service `vpn-web` (static serve ou Node SSR) |
| API (backend) | Auth, quotas, génération, admin | Railway service `vpn-api` (Uvicorn `$PORT`) |
| Base de données | Users, quotas, spins | Railway Postgres (plugin) ou Neon |
| Email | OTP, transactionnel | Brevo |
| Domaine | vpn-files-generator.hacker-pro.me | Namecheap CNAME → Railway |

Un **projet Railway** regroupe API + Web + Postgres. Variables par service.
Voir pack `railway-deploy/` et `GUIDE-RAILWAY.md`.

## Front
- Vite, React, TanStack Router, Tailwind.
- Routes : home, about, génération, guides, account, premium, history, admin.
- Auth client : JWT (sessionStorage ou équivalent code).
- API via variable d’env type `VITE_API_URL`.
- SEO : meta, JSON-LD, `/configs/*`, `/fr/*`.

## Backend
- FastAPI (Python) serverless Vercel.
- Un seul entrypoint ASGI cohérent.
- Auth OTP, quotas, génération multi-format, roue, étoiles, diamants, admin.

### Variables (noms indicatifs seulement)
- `DATABASE_URL`
- `JWT_SECRET` / `SECRET_KEY`
- Clés Brevo + expéditeur authentifié
- `FRONTEND_URL` / CORS
- Feature flags si présents  

**Ne jamais inventer les valeurs.**

## Email (Brevo)
OTP et mails transactionnels ; domaine authentifié SPF/DKIM ; expéditeur sur domaine vérifié.

## Auth
Inscription / login → OTP Brevo → JWT → génération uniquement si connecté.

## Mobile
KMP / Android consomme la même API publique ; aligner formats et auth avec le web.

## Anti-bot (sans CB obligatoire)
Honeypot, rate limit API, Cloudflare Turnstile (offre gratuite possible).

## Qui touche quoi

| Demande | Cible |
|---------|--------|
| Textes, meta, UX | Front |
| OTP, quota, fichier, roue serveur | API |
| DNS | Namecheap + Vercel |
| Délivrabilité mail | Brevo + DNS |

---

# 4. Parcours utilisateur

```
Landing → Compte (inscription / login + OTP)
       → VPN (HA en tête, Orange, NPV…)
       → Pays
       → Réseau (limites + upsell Orange si pertinent)
       → Animation génération
       → Download + confettis
       → Test vitesse
       → Partage (Premium) OU upsell Premium
```

**Règle :** génération = compte connecté. Sinon CTA login/inscription uniquement.

## Landing
- Présentation pro, génération à la demande.
- Formats prioritaires visibles.
- CTA Générer.
- Roue, news bot / free surf si activés.
- Menu explicite : Quoi de neuf, Roue, Premium via parrainage, Contact, Contribuer, Autres services.
- Chat support/users si admin autorise.

## Auth
Formulaire visible ; OTP Brevo ; session → droits selon quota.

## Tunnel 3 étapes
**A. VPN** — logos + disclaimer propriété ; ordre HA → Orange → NPV → autres ; demande d’ajout format.  
**B. Pays** — demande d’ajout pays.  
**C. Réseau** — MTN CM : ~250 Mo + upsell Orange ; si Orange : note lenteur possible + CTA Orange illimité rapide.

## Pendant génération (info-bulles)
1. Récupération des choix…  
2. Paramètres optimisés…  
3. Injection…  
4. Création et envoi du fichier…  
Puis confettis.

## Après succès
- Download fonctionnel.
- Test de vitesse.
- Bonne vitesse → partage mis en avant (Premium selon barème).
- Faible vitesse + free → Premium.
- Quota atteint → message marketing Premium (pas seulement bouton disabled).

## Roue
Expérience type casino ; résultat lisible ; flèche = gain ; **pas de tours infinis** ; tour extra possible via étoiles ; probabilités non publiques.

## Premium
Achat/contact admin, parrainage, étoiles/séries (ex. jour compté si usage significatif type ≥ 15 min — détail pas forcément public), roue (faible volume). Diamants surtout via admin.

## Checklist UX post-maj
- [ ] Menu n’overlay pas le site  
- [ ] Pas « Générer (connexion) » si déjà connecté  
- [ ] Download OK  
- [ ] Share Telegram / WhatsApp OK  
- [ ] Roue : quota + résultat + flèche  
- [ ] Quota max → message Premium  
- [ ] Logos + disclaimer  
- [ ] Branding projet (pas Lovable)

---

# 5. Concurrence & positionnement

## Types d’acteurs
- **Dumps** (Telegram, listes de fichiers) : fichiers périmés.
- **Tutos SNI manuels** : effort élevé, pas one-click.
- **Mono-format** : un seul client (ex. import NPV).
- **Portails proches** (ex. vpn-config-generator.in) : inspirer la clarté UX, ne pas copier le contenu.

## Angle à répéter

| Critère | Dumps / tutos | Nous |
|---------|---------------|------|
| Fraîcheur | Souvent vieux | Créé au clic |
| Formats | 1 écosystème souvent | HA + Orange + NPV + autres |
| Compte | Rare | Oui — quota, Premium |
| Limites | Peu dites | Annoncées |
| Import | Lien brut | Guides + parcours |

**Phrase type :** *We generate HA Tunnel, Orange unlimited and NPV Tunnel configs on demand — not recycled uploads from a channel.*

## SEO vs SERP
Prioriser « [format] config generator », guides d’import, home multi-format. Éviter de ne viser que « free config telegram ».

## Surveillance légère
1× / mois SERP `ha tunnel config`, `npv tunnel config`, `orange unlimited vpn config` ; noter aperçus IA.

## Ne pas imiter
Spam de liens expirés, promesses de connexion permanente, simple listing sans compte.

---

# 6. Changelog (synthèse)

## 2026-12-27 — Hébergement Railway
- Cible de déploiement documentée : **Railway** (API Uvicorn + web + Postgres) à la place de Vercel.
- Pack `railway-deploy/` : GUIDE-RAILWAY.md, railway.toml, Dockerfile, .env.example.
- DNS custom domain Namecheap → CNAME Railway ; `VITE_API_URL` = URL API Railway.

## 2026-12-23 — Pack Knowledge unifié
- Document tout-en-un pour Projet ChatGPT.
- Priorité HA → Orange → NPV.
- Aucune formulation d’accès réseau permanent « gratuit pour toujours ».

## 2026-12 (synthèse travaux récents)
- SEO answer-first, titles/meta, FAQ, GSC/Bing, focus 3 formats.
- UX : 3 étapes, confettis, compte obligatoire, upsell Premium, roue plafonnée, share, logos + disclaimer, anti-Lovable, menu, chat optionnel.
- Ops : API FastAPI Vercel, site Vercel, Brevo, domaine vpn-files-generator.hacker-pro.me, étoiles/diamants admin, migrations Postgres selon besoin.

## Modèle pour la suite
```text
## YYYY-MM-DD — Titre court
- Front : …
- API : …
- SEO : …
- Ops : …
```

---

# 7. Tâches types

## A. SEO hebdo
1. GSC 28 j (ou CSV / @Chrome lecture seule).  
2. Top requêtes & pages.  
3. Filtre ha tunnel | orange | npv.  
4. Position 8–20 ou CTR < 3 % → nouveaux title/meta/lead.  
5. FAQ schema OK.  
6. Request indexing après deploy.

## B. Nouvelle page format
Title, meta, H1, lead 40–60 mots, CTA Générer, import, FAQ + JSON-LD, liens internes HA/Orange/NPV/Premium.

## C. Analyse GSC
Tableau requête | clics | impr. | CTR | position ; 5 actions ; priorité HA/Orange/NPV ; ne pas inventer les chiffres.

## D. Déploiement Vercel
Front : build, domaine, URL API.  
API : DB, JWT, Brevo, CORS, un entrypoint.  
Smoke : OTP, générer HA, download, 1 spin roue.

## E. Bug roue
Quota serveur → affichage gain → angle flèche → disable + message → tour étoiles si configuré.

## F. Bug OTP
Logs Brevo, SPF/DKIM, expéditeur, env Vercel, spam user.

## G. Quota / Premium
Message marketing clair ; chemins parrainage / Premium / étoiles selon barème affiché.

## H. About / home
Problème fichiers périmés → génération au clic → 3 formats → compte/Premium → CTA.

## I. Computer Use (@Chrome) — exemple
```text
@Chrome
Sur l’onglet Google Search Console déjà ouvert pour
vpn-files-generator.hacker-pro.me, lit les Performances 28 jours.
Résume top requêtes et pages. Priorise ha tunnel, orange, npv.
Ne modifie aucun réglage.
```

## J. « Maj le site »
Liste des fichiers → plan SEO/UX/API → patch/zip → smoke test.  
Ne pas retirer roue, FAQ, news, engagement sans demande explicite.

---

*Fin du dossier projet. Mettre à jour la section 6 après chaque déploiement important.*
