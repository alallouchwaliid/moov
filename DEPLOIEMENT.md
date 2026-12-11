# Mettre le backend MOOV en ligne

## Option recommandée : PythonAnywhere (gratuit, sans carte bancaire)

Résultat : l'API à l'adresse `https://waliiiiiid.pythonanywhere.com/api/`, base SQLite, HTTPS inclus.

### 1. Créer le compte

Sur https://www.pythonanywhere.com : **Pricing & signup → Create a Beginner account**.
Le nom d'utilisateur choisi donne l'adresse du site (ex. `moovapp` → `moovapp.pythonanywhere.com`).

### 2. Créer la web app

Onglet **Web → Add a new web app → Next → Manual configuration** (pas « Django ») → **Python 3.12** → Next.

### 3. Récupérer le code et tout installer

Onglet **Consoles → Bash**, puis :

```bash
git clone https://github.com/alallouchwaliid/moov.git
```

```bash
bash ~/moov/deploy/pythonanywhere/setup.sh
```

Le script (3 à 5 minutes) installe les dépendances, crée `backend/.env` avec une clé secrète, la base de données, les données de démo, configure le fichier WSGI, puis demande l'email et le mot de passe du compte administrateur.

### 4. Activer

Onglet **Web** :

1. **Virtualenv** : `/home/<votre-nom>/.virtualenvs/moov`
2. **Security → Force HTTPS** : activé
3. Bouton vert **Reload**

Vérifiez : `https://waliiiiiid.pythonanywhere.com/api/trips/`, `/api/docs/` et `/admin/`.

### Envoi des emails (codes de vérification des communautés)

Pour que les étudiants reçoivent le code à 6 chiffres sur l'email de leur école, il faut un compte d'envoi.
Les comptes gratuits PythonAnywhere peuvent envoyer des emails **via Gmail** :

1. Créez un compte Gmail dédié (ex. `moov.app.maroc@gmail.com`) et activez la **validation en deux étapes**.
2. Sur https://myaccount.google.com/apppasswords, créez un **mot de passe d'application** (16 caractères).
3. Sur PythonAnywhere, ajoutez à la fin de `~/moov/backend/.env` (console Bash : `nano ~/moov/backend/.env`) :

```
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=moov.app.maroc@gmail.com
EMAIL_HOST_PASSWORD=le-mot-de-passe-d-application
DEFAULT_FROM_EMAIL=MOOV <moov.app.maroc@gmail.com>
```

4. Testez l'envoi depuis la console Bash (remplacez par votre adresse) :

```
cd ~/moov/backend && ~/.virtualenvs/moov/bin/python manage.py test_email votre.adresse@gmail.com
```

   - « Email envoyé » : c'est bon (regardez aussi dans les spams).
   - `SMTPAuthenticationError` : mauvais mot de passe d'application, ou validation en deux étapes non activée.
   - « Aucun serveur SMTP configuré » : les lignes ne sont pas dans `backend/.env`.
5. Bouton **Reload** dans l'onglet Web.

Le mot de passe d'application peut être collé avec ou sans espaces.
Les emails universitaires filtrent parfois les messages : si un étudiant ne reçoit rien, qu'il regarde ses spams / sa quarantaine, ou utilise la carte étudiant.

Sans cette configuration, la vérification par email affiche une erreur et seule la vérification par carte étudiant fonctionne.

### Communautés (écoles)

La liste des 33 écoles d'ingénieurs et les domaines email de leur université sont créés automatiquement à la mise à jour.
Pour corriger un domaine ou ajouter une école : `/admin/` → **Communautés** → **Universités**.
Les cartes étudiant à valider sont dans **Appartenances** (filtre *En attente*) → cocher → action **Valider** ou **Refuser**. La photo est supprimée après la décision.

### Mettre à jour après un `git push`

```bash
cd ~/moov && git pull && bash deploy/pythonanywhere/setup.sh
```

Puis **Reload** dans l'onglet Web.

### Limites du compte gratuit

- La web app doit être **prolongée une fois par mois** : onglet Web → bouton « Run until 1 month from today ».
- Base **SQLite** (pas de PostgreSQL ni MySQL sur les nouveaux comptes gratuits) : suffisant pour un projet étudiant.
- 512 Mo d'espace disque, puissance limitée : adapté à une démo, pas à des milliers d'utilisateurs.

---

## Brancher l'application mobile

**Sans recompiler** : écran de connexion → icône serveur en haut à droite → `https://waliiiiiid.pythonanywhere.com/api`.

**APK pointant directement vers le serveur** (dans `mobile`) :

```bash
flutter build apk --release --split-per-abi --target-platform android-arm64 --dart-define=API_URL=https://waliiiiiid.pythonanywhere.com/api
```

---

## Version iPhone (application web installable)

Sans Mac ni compte Apple, MOOV est disponible sur iPhone en version web installable (PWA) :

1. Sur l'iPhone, ouvrir **Safari** à l'adresse https://waliiiiiid.pythonanywhere.com
2. Bouton **Partager** (carré avec une flèche) → **Sur l'écran d'accueil** → **Ajouter**
3. L'icône MOOV apparaît sur l'écran d'accueil et s'ouvre en plein écran, comme une app.

Même serveur et mêmes comptes que l'app Android. Fonctionne aussi sur ordinateur et Android (Chrome).

**Mettre à jour la version web** après une modification de l'app (dans `mobile`) :

```bash
powershell -ExecutionPolicy Bypass -File build_web.ps1
```

Puis `git add -A`, `git commit`, `git push`, et sur PythonAnywhere : `cd ~/moov && git pull` + bouton **Reload**.

Une vraie app iOS (App Store / TestFlight) nécessite un Mac (ou un service de compilation comme Codemagic) et un compte Apple Developer (99 $/an).

---

## Alternative : Render (PostgreSQL)

Le fichier [render.yaml](render.yaml) permet un déploiement Render (**New → Blueprint**). Selon les conditions du moment, Render peut demander une carte bancaire, limite la durée de vie de la base gratuite et met le serveur en veille après 15 min d'inactivité.
