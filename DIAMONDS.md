# Diamants, étoiles et roue

## Roue
- **1 tour gratuit / semaine** (semaine ISO).
- **Tours bonus** : payés en **étoiles** (défaut **8 ★** / tour, max **3** / semaine).
- Gains possibles : diamants (rares) ou étoiles (plus fréquentes) ou rien.

### Probabilités par défaut (poids / ~1000)
| Gain | Poids | ≈ % |
|------|------|-----|
| 1 ◆ | 40 | 4,0 % |
| 2 ◆ | 30 | 3,0 % |
| 3 ◆ | 20 | 2,0 % |
| 4 ◆ | 15 | 1,5 % |
| 5 ◆ | 10 | 1,0 % |
| 1 ★ | 120 | ~12 % |
| 2 ★ | 60 | ~6 % |
| 3 ★ | 25 | ~2,5 % |
| Rien | reste | majorité |

Chaque paliers diamant reste **strictement &lt; 5 %**.

## Produits diamant (coûts par défaut)
| Produit | ◆ |
|---------|---|
| HA Tunnel longue durée | 15 |
| Orange 7 j | 5 |
| Orange 15 j | 9 |
| Orange 30 j | 15 |

## Personnalisation admin
- `GET/PUT /api/v1/admin/reward-config` — coûts produits, poids roue, coût tour bonus, max tours bonus.
- `POST /api/v1/admin/grant-diamonds` — crédit ◆ (achat)
- `POST /api/v1/admin/grant-stars` — crédit ★

UI admin : formulaires « Créditer diamants / étoiles » et « Récompenses & roue ».

## Migration
`backend/sql/diamonds.sql`
