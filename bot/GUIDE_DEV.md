# Guide compte Développeur — VPN Files Generator

Ce guide est pour toi, admin de groupe ou de canal.
Le compte **DEV** sert à publier des fichiers VPN **à ton image**, sans les envoyer à la main chaque jour.

Le propriétaire du bot active ton compte. Ensuite, tu remplis tes paramètres **en privé** avec le bot.

---

## 1. À quoi sert le compte DEV

| Tu gagnes | Détail |
|-----------|--------|
| Moins de travail | Les fichiers partent sans que tu sois collé au téléphone |
| Ton image | Tes payloads, tes SSH, tes SNI, tes messages |
| Régularité | Publications programmées dans ton groupe / canal |
| Usage privé | Tu génères aussi pour toi, avec tes paramètres en priorité |

Si un paramètre n’est pas rempli, le bot utilise **ses** paramètres par défaut.
Dès que tu en ajoutes, **les tiens passent en premier** (génération privée et publications liées à ton compte).

---

## 2. Ce que fait le propriétaire (pas toi)

Tu n’as pas à taper ces commandes. C’est le propriétaire qui :

1. Active ton compte : `/adddev <ton_id_telegram>`
2. Relie ton compte à ton groupe ou canal : `/linkdev <ton_id> <chat_id>`
3. Programme les publications : `/schedule ...`
4. Peut retirer le lien (`/unlinkdev`) ou le compte (`/deldev`)

**Ton identifiant Telegram** : envoie `/start` au bot [@userinfobot](https://t.me/userinfobot), il te donne ton `Id`.

**L’identifiant du groupe / canal** (`chat_id`) commence souvent par `-100`. Le propriétaire te le demandera, ou le récupère quand le bot est admin du canal.

Sans `/linkdev`, tes fichiers **ne partent pas** dans le groupe. Tu peux quand même générer en privé.

---

## 3. Première chose à faire

Ouvre une conversation **privée** avec le bot (pas dans le groupe) et envoie :

```
/dev
```

Tu dois voir le menu :

- chats liés (groupes / canaux)
- commandes payloads, SNI, SSH, messages
- aides

Si le bot répond « Compte développeur requis », ton accès n’est pas encore activé : contacte le propriétaire.

Aides intégrées au bot :

| Commande | Sujet |
|----------|--------|
| `/helpdev` | vue d’ensemble |
| `/helppayload` | payloads |
| `/helpsni` | SNI |
| `/helpssh` | comptes SSH |
| `/helpcongmess` | messages de config |

Pour annuler un assistant en cours : `/cancel`

---

## 4. Ordre conseillé (15–20 minutes)

Fais-le **une fois**, puis tu ne touches plus que pour mettre à jour.

1. Ajouter au moins **2 payloads** par réseau que tu vises (`/addpayload`)
2. Ajouter au moins **1 SNI** par réseau (`/addsni`)
3. Ajouter tes **comptes SSH** encore valides (`/addssh`)
4. Ajouter **2 ou 3 messages** de config (`/setcongmess`)
5. Dire au propriétaire : « c’est prêt, tu peux programmer »

Sans payload pour un pays / réseau, le bot prend un payload global.
Sans SSH à toi, il prend un compte du bot.
Sans message, il prend un message du bot.

---

## 5. Payloads

Un payload est lié à un **pays** et un **réseau** (MTN, Orange, Camtel, etc.).

### Ajouter

```
/addpayload
```

Le bot demande, dans l’ordre :

1. le pays (boutons)
2. le réseau (boutons)
3. le texte du payload (colle-le tel quel)
4. la quantité en Mo

**Quantité**

- un nombre, ex. `250`
- `0` = **illimité**

### Lister

```
/listpayload
```

Chaque ligne a un numéro, ex. `#12`.

### Supprimer

```
/delpayload 12
```

Remplace `12` par l’id affiché. Tu ne peux supprimer que **tes** payloads.

### Conseils

- Plusieurs payloads pour le même pays + réseau : le bot en choisit un.
- Un payload MTN Cameroun ne sert pas pour Orange.
- Colle le payload sans le modifier (espaces, retours à la ligne, majuscules).

---

## 6. SNI

Même logique : pays + réseau + nom d’hôte.

### Ajouter

```
/addsni
```

1. pays
2. réseau
3. SNI, ex. `www.example.com` (sans `https://`)

### Lister / supprimer

```
/listsni
/delsni 4
```

---

## 7. Comptes SSH

Format **strict**, une seule ligne :

```
ip:port@username:password
```

Exemples :

```
140.99.130.152:22@user:monMotDePasse
1.2.3.4:443@client01:secret
```

### Ajouter

```
/addssh
```

1. Envoie la ligne `ip:port@username:password`
2. Le bot demande la date d’expiration du **compte SSH**

Date :

```
31/12/2026
```

`0` si tu ne veux pas de date (ou compte sans limite connue).

Le **port**, c’est toi qui le choisis dans la ligne (`:22`, `:443`, `:80`, etc.).

### Lister / supprimer

```
/listssh
/delssh 7
```

La liste affiche `ip:port@username` et la date. Le mot de passe n’est pas réaffiché en clair dans la liste.

### À ne pas faire

- espaces autour de `:` ou `@`
- oublier le port
- envoyer `user:pass@ip:port` (mauvais ordre)
- laisser un compte déjà expiré : supprime-le avec `/delssh`

---

## 8. Messages de configuration (configmessage)

Ce texte apparaît dans le fichier (message vu par l’utilisateur dans l’appli VPN).

Ils ne sont **pas** liés à un pays ou un réseau.
S’il y en a plusieurs, **un est tiré au hasard** à chaque fichier.

### Ajouter

```
/setcongmess
```

Envoie ensuite le texte. Le HTML simple est accepté, ex. :

```html
<b>CONFIG GROUPE</b><br>Valable selon la date du fichier
```

### Lister / supprimer

```
/showcongmess
/delcongmess 3
```

Ajoute 2 ou 3 variantes (promo du groupe, contact, rappel). Évite un seul message trop long.

---

## 9. Générer un fichier pour toi (test)

En privé avec le bot :

```
/start
```

(Si le bot te propose `/gen`, utilise `/gen`.)

Tu choisis le VPN, le pays, le réseau.  
Pour cette génération, **tes** payloads, SNI, SSH et messages sont utilisés en priorité.

Sers-t’en pour vérifier qu’un fichier s’importe avant de demander une publication automatique.

---

## 10. Publications automatiques dans ton groupe

Tu ne programmes pas toi-même. Le propriétaire lance une planification du type :

```
/schedule <chat_id> <ton_id> <début> <fin> <toutes_les_X_heures> <vpn>
```

Exemple (à titre d’info) :

```
/schedule -100123456789 555555 08/10/2026 08:00 20/10/2026 22:00 6 random
```

Ça veut dire : dans ce canal, avec **tes** paramètres, du 8 au 20 octobre, un fichier toutes les 6 heures. Pays et réseau sont tirés au hasard. Le nom du fichier contient le pays.

VPN possibles selon la version du bot : `ehi`, `netmod`, `darktunnel`, `hat`, `socksip`, `zivpn`, ou `random`.

**Conditions pour que ça parte :**

1. Ton compte DEV est actif
2. Le chat est lié (`/linkdev`) — vérifie avec `/dev`, ligne « Chats liés »
3. Le bot est **admin** du canal / groupe, avec le droit d’envoyer des messages
4. Tu as mis tes paramètres (sinon ce sont ceux du bot)

Les publications ne sont pas à la minute près : elles partent quand le bot se réveille et qu’une publication est due.

---

## 11. Fiche mémo

```
/dev                  menu + chats liés
/addpayload           pays → réseau → payload → Mo (0 = illimité)
/listpayload
/delpayload <id>

/addsni               pays → réseau → sni
/listsni
/delsni <id>

/addssh               ip:port@username:password puis date JJ/MM/AAAA ou 0
/listssh
/delssh <id>

/setcongmess          texte (tiré au hasard)
/showcongmess
/delcongmess <id>

/start                test privé (tes params d’abord)
/cancel               arrêter l’assistant
```

---

## 12. Problèmes fréquents

| Ce que tu vois | Cause | Quoi faire |
|----------------|--------|------------|
| Compte développeur requis | accès pas activé | demander `/adddev` au propriétaire |
| Chats liés : (aucun) | groupe pas relié | demander `/linkdev` |
| Rien ne se publie | pas de schedule, ou bot pas admin | prévenir le propriétaire |
| Mauvais payload | mauvais pays / réseau, ou liste vide | `/listpayload` puis `/addpayload` |
| SSH refusé | format ou compte expiré | refaire `/addssh`, vérifier `ip:port@user:pass` |
| Fichier avec le message du bot | aucun configmessage à toi | `/setcongmess` |
| L’assistant ne répond plus | un wizard est resté ouvert | `/cancel` puis recommencer |

Tu ne peux pas modifier ou supprimer les paramètres d’un autre DEV. Chaque compte ne voit que les siens.

---

## 13. Bonnes pratiques

- Teste **un** fichier en privé avant la première publication auto.
- Mets une **date d’expiration réelle** sur les SSH.
- Garde au moins 2 payloads par réseau important.
- Change le configmessage quand tu changes de promo, sans toucher au reste.
- Ne partage pas tes lignes SSH en clair dans le groupe : seulement en privé avec le bot.

Questions : réponds à ce message. Le propriétaire active le compte, relie le canal et programme les envois.
