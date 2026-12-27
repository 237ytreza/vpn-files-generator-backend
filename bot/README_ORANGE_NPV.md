# Orange Illimité + NPV Tunnel

## Changement
Le menu Orange Illimité (4 jours) propose désormais 3 formats :
- NetMod (.nm)
- Dark Tunnel (.dark)
- **NPV Tunnel (.npvt)**  ← nouveau

## Fichiers
- app/services/orange2_core.py
- app/services/orange2_generation.py
- app/bot/orange2_flow.py
- orange2 final/template-npvt.npvt
- + stack NPV (npv tunnel final/, plugin, generator, config, runtime, ui)

## Déploiement
Fusionner dans le dépôt → commit main → Vercel Ready.
Tester : bouton Orange 4 jours → NPV Tunnel → serveur → recevoir ORANGE_ILLIMITE.npvt
