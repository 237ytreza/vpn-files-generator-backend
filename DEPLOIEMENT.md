# Voir aussi **GUIDE_DEPLOY_VERCEL.md** (déploiement Vercel API + Web pas à pas, credentials complets).

# Livraison Web bilingue + Android — version 4

## Contenu
- `web/` : nouveau site React / TanStack Start, anglais par défaut (`/`) et français (`/fr`), générateur, compte, historique, Premium, administration, six guides par langue.
- `kmp/` : client Android/Kotlin et ancien client Web KMP, repris de la v3 avec API de production préconfigurée et wrapper Gradle 8.7 ajouté. L’ordre du bloc pluginManagement a été corrigé.
- `backend/` : sources FastAPI v3 avec correctifs HAT en mémoire et dates Premium/Orange ; ancienne règle de réécriture Vercel retirée.
- Ce ZIP contient les sources, pas un APK signé ni une compilation Web de production. Aucun identifiant réel ni secret n’est inclus.

## 1. Déployer le nouveau site sur Vercel (CMD Windows)
Prérequis : Node.js 22 LTS ou version compatible Vite 8 (>=22.12), Bun, compte Vercel.
Installer Bun au besoin avec `npm install -g bun`.

Extraire le ZIP, puis :
```cmd
cd /d "C:\votre-dossier\vpn-files-generator-v4\web"
bun install --frozen-lockfile
```
Créer un **nouveau projet Vercel pour le site**, distinct du projet API déjà actif. Importer les sources Web, avec Root Directory = `web` si tout le ZIP est dans un même dépôt. Framework : Other ; commande d’installation `bun install --frozen-lockfile` ; commande de compilation `bun run build` ; ne pas imposer un dossier statique de sortie : Nitro produit la Build Output API Vercel.

### Variables du projet Web
| Variable | Format | Contraintes |
|---|---|---|
| `VITE_API_BASE_URL` | `https://vpn-files-generator-backend.vercel.app` | Origine HTTPS de l’API, sans `/api/v1`, sans barre finale. Publique, pas de secret. |
| `VITE_SITE_URL` | `https://votre-site.vercel.app` ou domaine final | Obligatoire pour la compilation de livraison et les liens SEO. Origine HTTPS seule, aucun chemin, aucune barre finale. Utiliser le vrai domaine final. |
| `DEPLOY_TARGET` | `vercel` | Valeur exacte ; sélectionne le rendu serveur Vercel via Nitro. |
| `VITE_PREMIUM_URL` | URL HTTPS de commande/contact | Facultative. Sans elle le site n’invente ni paiement ni prix et indique que l’administrateur active les abonnements. |

Les variables `VITE_*` sont publiques dans le navigateur : ne jamais y mettre JWT_SECRET, mot de passe ou clé privée. Elles sont prises en compte lors de la compilation ; redéployer après modification.

Déploiement local facultatif via CMD :
```cmd
set VITE_API_BASE_URL=https://vpn-files-generator-backend.vercel.app
set VITE_SITE_URL=https://VOTRE-VRAI-DOMAINE
set DEPLOY_TARGET=vercel
bun run build
npx vercel deploy --prebuilt --prod
```
La commande utilise le rendu serveur ; ce n’est pas un simple dossier statique à déposer. Pour tester localement : `bun run dev`.

## 2. Autoriser le site sur l’API existante
Dans le projet Vercel de l’API, régler `CORS_ORIGINS` sur l’origine exacte du nouveau site, par exemple `https://votre-site.vercel.app`. Si plusieurs sites sont autorisés, utiliser le format accepté par la configuration de votre API (liste séparée par virgules). Éviter `*` en production ; conserver seulement les origines nécessaires. Redéployer l’API après modification.
Ne pas recréer la base existante et ne pas écraser les tables du bot.

## 3. Construire Android (CMD)
Prérequis : JDK 17, Android Studio/SDK, SDK Android 34 installé, accès Internet pour Gradle et les dépendances.
L’URL d’API est déjà réglée dans `kmp\androidApp\build.gradle.kts`.
Créer `kmp\local.properties` si Android Studio ne le fait pas, par exemple `sdk.dir=C:/Users/VOTRE_NOM/AppData/Local/Android/Sdk` (chemin réel, jamais livré dans le ZIP).
```cmd
cd /d "C:\votre-dossier\vpn-files-generator-v4\kmp"
gradlew.bat :androidApp:assembleDebug
```
APK de test : `androidApp\build\outputs\apk\debug\androidApp-debug.apk`.
Pour une version publiable, configurer une clé de signature privée via Android Studio **Generate Signed Bundle / APK**. Ne jamais committer le keystore ni ses mots de passe. Puis :
```cmd
gradlew.bat :androidApp:assembleRelease
```
La livraison ne fournit pas de signature ni de validation sur téléphone. La compilation KMP/Android n’a pas été exécutée dans cet environnement sans SDK.

## 4. Ancien site KMP (optionnel)
Le site `web/` est recommandé pour le SEO. Le module KMP Web reste livré pour compatibilité, pas comme site SEO principal.
```cmd
cd kmp
gradlew.bat :webApp:jsBrowserDistribution
```
Publier `webApp\build\dist\js\productionExecutable\` sur un hébergement statique. Compilation non vérifiée dans cet environnement.

## 5. Backend déjà déployé
Ne pas le redéployer sans nécessité. L’archive en conserve les sources et correctifs.
Pour un projet Vercel API neuf, déployer le contenu de `backend/` comme racine de projet, conserver les variables privées déjà configurées (DATABASE_URL, JWT_SECRET, SSH_DB_KEY, etc.), OUTPUT_DIR=/tmp/output et votre configuration d’email. Ne pas utiliser les variables du projet Web pour les secrets API.

## 6. Vérification après mise en ligne
1. Ouvrir `/`, `/fr` et les guides `/configs/ha-tunnel-plus` et `/fr/configs/ha-tunnel-plus`.
2. Vérifier titres, descriptions, canonicals et hreflang dans le HTML reçu.
3. Vérifier `/sitemap.xml` (18 URLs publiques) et `/robots.txt` ; soumettre le sitemap à Google Search Console.
4. S’inscrire, vérifier l’email, se connecter avec un compte de test dédié.
5. Choisir un pays/réseau réellement disponible, générer, télécharger, puis retélécharger via Mes fichiers.
6. Vérifier le quota avant/après. Chaque génération réelle peut consommer un quota.
7. Tester l’accès admin avec un compte admin et son refus avec un compte standard.

## Limites connues
- L’API exige une connexion même pour son catalogue. Aucun pays/réseau indisponible n’est inventé dans les pages publiques.
- Paiement, tarifs et contact Premium doivent être fournis ; ils ne sont pas inventés.
- Le stockage local peut être effacé ou saturé ; télécharger chaque fichier important. Les fichiers serveur peuvent disparaître entre invocations serverless.
- Les identifiants de session Web sont gardés dans sessionStorage, supprimés à la fermeture de l’onglet. Les fichiers locaux sont séparés par compte. Sur le client KMP existant, les mécanismes de stockage d’origine sont conservés.
- Les tests Web authentifiés ont utilisé une API simulée. Aucun compte réel ni quota de production n’a été modifié dans cette livraison.
- Le déploiement final Vercel, la signature Android et le comportement sur téléphone restent à vérifier par l’utilisateur.
- Aucun classement Google ni score PageSpeed n’est garanti.
