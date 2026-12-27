# Patch intro publication + Orange + guide DEV

## Fichiers à copier tels quels

| Destination dans le repo | Fichier du zip |
|--------------------------|----------------|
| `app/bot/orange.py` | `app/bot/orange.py` |
| `app/bot/schedule_ui.py` | `app/bot/schedule_ui.py` **(nouveau)** |
| `app/bot/admin_pub_dev.py` | `app/bot/admin_pub_dev.py` **(nouveau)** |
| `guides/GUIDE_DEV.md` | `guides/GUIDE_DEV.md` **(nouveau)** |

## 1. `app/services/scheduler.py`

Dans `run_job`, **juste avant** la boucle qui envoie les documents aux `chat_id`, ajoute :

```python
from app.bot.schedule_ui import send_publication_intro
```

Puis, pour **chaque** `chat_id` de `target_ids`, **une fois par job** (pas une fois par fichier) :

```python
# Avant la génération / envoi des fichiers :
for chat_id in target_ids:
    await send_publication_intro(bot, chat_id, session)
```

Place ce bloc **avant** le `for file_index in range(...)` (ou juste avant le premier `send_document`, mais une seule fois par chat et par run).

Exemple d’emplacement logique :

```python
target_ids = [...]
# ... sélection params ...

for chat_id in target_ids:
    await send_publication_intro(bot, chat_id, session)

for file_index in range(max(1, job.files_per_run)):
    ...
    for chat_id in target_ids:
        await bot.send_document(...)
```

## 2. `app/bot/runtime.py` (ou `app/bot/runtime.py` selon ton arborescence)

Imports :

```python
from app.bot.admin_pub_dev import setpubintro, setdevguide
```

Handlers :

```python
application.add_handler(CommandHandler("setpubintro", setpubintro))
application.add_handler(CommandHandler("setdevguide", setdevguide))
```

## 3. `app/bot/admin.py` — fonction `adddev`

Après le `commit` qui crée le compte DEV, remplace le simple `reply_text` par :

```python
from app.bot.admin_pub_dev import notify_new_dev

# ... après await session.commit()
sent = await notify_new_dev(
    context.bot,
    context.application.bot_data["session_factory"],
    tid,
)
extra = (
    ""
    if sent
    else "\n⚠️ Le dev doit d'abord ouvrir le bot (/start) pour recevoir le guide en privé."
)
await update.effective_message.reply_text(
    f"Compte développeur créé pour {tid}.\n"
    f"Liez un groupe : /linkdev {tid} <chat_id>{extra}"
)
```

## 4. Commandes admin après deploy

| Commande | Rôle |
|----------|------|
| `/setpubintro` | Voir / changer le message d’intro des pubs |
| `/setpubintro -` | Revenir au texte par défaut |
| `/setdevguide` | Voir le guide (répondre à un .md pour le changer) |
| `/setdevguide -` | Guide par défaut (`guides/GUIDE_DEV.md`) |

## 5. Commit

```bat
git add app/bot/orange.py app/bot/schedule_ui.py app/bot/admin_pub_dev.py app/bot/admin.py app/bot/runtime.py app/services/scheduler.py guides/GUIDE_DEV.md
git commit -m "Intro pub + boutons, orange sans source, guide auto au /adddev"
git push origin main
```
