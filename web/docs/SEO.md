# SEO bilingue — périmètre et recherches
Date : 6 décembre 2026.

## Recherche qualitative (pas de volumes chiffrés)
Les pages observées associent le nom de l’application, l’extension, le téléchargement, le pays et le réseau. Une recherche Web ne fournit pas les volumes mensuels ni les habitudes de tous les internautes : aucune statistique « 90 % », aucun volume ou classement garanti n’est affirmé.

Sources consultées :
- https://vpn4pros.com/ha-tunnel-plus-config-files-for-all-countries/ — choix par pays/opérateur, date/extension, importation et dépannage.
- https://temovision.com/fr/fichier-de-configuration-ha-tunnel-plus/ — requêtes francophones de téléchargement de fichiers HA Tunnel.
- https://sfile.co/b65o9PIGpU7 — exemple de fichier NetMod Syna .nm distribué en téléchargement.

## Groupes de requêtes ciblés
| Intention | Anglais | Français |
|---|---|---|
| Outil | VPN config file generator | générateur de fichiers VPN |
| HA Tunnel | HA Tunnel Plus config file download, .hat file import | fichier HA Tunnel Plus, importer un fichier .hat |
| NetMod | NetMod Syna .nm configuration | configuration NetMod Syna .nm |
| Autres formats | DarkTunnel .dark config, SocksIP .sip file, ZIVPN configuration | fichier DarkTunnel .dark, fichier SocksIP .sip, configuration ZIVPN |
| Dépannage | config not connecting, expired config file | configuration VPN ne se connecte pas, fichier expiré |

Ne cibler des pages pays/opérateurs que lorsque la couverture réelle et du contenu distinct sont disponibles. Pas de fausses pages « working today », pas de millésimes renouvelés artificiellement ni de promesses d’Internet gratuit/illimité.

## Réalisé
- HTML rendu côté serveur par TanStack Start pour les pages publiques.
- `/` anglais, `/fr` français, six guides dédiés par langue.
- Titles, descriptions, Open Graph et Twitter Cards propres à chaque page ; pas d’image sociale fictive.
- Canonicals et hreflang réciproques `en`, `fr`, `x-default` générés à partir de VITE_SITE_URL.
- Sitemap de 18 URLs publiques avec variantes linguistiques et exclusions des espaces compte/historique/admin.
- Données structurées WebApplication et TechArticle limitées au contenu visible, sans note, prix ou témoignage inventé.
- Comptes/historique/admin en noindex ; liens internes entre guides.

## Après déploiement
Vérifier Search Console et PageSpeed avec le domaine réel ; suivre les impressions, clics, requêtes et pages par langue. Prioriser ensuite les expressions réellement visibles. Les résultats enrichis FAQ sont principalement réservés par Google aux sites gouvernementaux/de santé reconnus ; le balisage HowTo ne garantit plus de résultat enrichi. Ne pas promettre ces affichages.
