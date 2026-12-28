# Vérifications de cette livraison

- Compilation/typecheck automatique du projet : OK au dernier contrôle.
- 5 tests Vitest : routage principal, anglais par défaut, URL française distincte, guides bilingues distincts, préservation des octets Base64.
- Chromium 1280×1000 et 390×844 : accueil, changement EN/FR, guide français et navigation mobile ; pas de débordement horizontal.
- API simulée isolée : connexion, pays/réseau, requête de génération HAT, téléchargement binaire, historique et retéléchargement, affichage admin. Les octets téléchargés `[0,1,255,128]` sont conservés à l’identique ; aucune erreur JavaScript observée.
- API de production : `/health` répond 200 `{"status":"ok"}` ; catalogue sans jeton refusé. OpenAPI consulté pour les schémas.
- Aucun test authentifié sur la production : aucun identifiant réel disponible dans cette session ; aucune consommation de quota ni modification de compte réelle.
- Les sources KMP sont reprises de l’archive existante, préconfigurées ; APK, signature et compilation KMP non vérifiés faute d’environnement Android/JDK dédié.
- Export Vercel configuré, déploiement final non exécuté ici.
