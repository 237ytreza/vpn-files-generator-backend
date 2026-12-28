# Configuration Brevo (e-mails transactionnels)

## Variables Vercel (projet API)

| Variable | Exemple | Où la trouver |
|----------|---------|----------------|
| `BREVO_API_KEY` | `xkeysib-…` | Brevo → **SMTP & API** → **Clés API** → Créer une clé (Transactional) |
| `BREVO_FROM_EMAIL` | `noreply@votredomaine.com` | Doit être un **expéditeur vérifié** dans Brevo |
| `BREVO_FROM_NAME` | `VPN Files Generator` | Nom affiché (optionnel) |

Retirez ou laissez vides les anciennes `SENDGRID_*` (ignorées par le code).

## Checklist Brevo

1. Compte avec **envoi autorisé** (plus de bannière « en cours d’examen »).
2. **Expéditeurs** : ajouter et vérifier l’e-mail (ou le domaine).
3. Créer une **clé API** avec droit d’envoi transactionnel.
4. Coller les 3 variables sur Vercel → **Redeploy** l’API.
5. Tester une inscription sur le site : le code doit arriver en boîte (et spam).

## Endpoint utilisé

`POST https://api.brevo.com/v3/smtp/email` (pas de package Python tiers).
