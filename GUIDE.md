# JayClem Sports — guide de mise en ligne et d'utilisation

Ce guide est écrit pour quelqu'un qui ne code pas. Chaque étape se fait dans le navigateur, sur github.com.

## Comment ça marche
- Le code de l'appli est rangé dans un **dépôt GitHub** (`jayclem-sports`).
- Toutes les **3 heures**, un robot de GitHub (« GitHub Actions ») :
  1. vérifie le code (plus de 200 tests) ;
  2. va chercher les matchs, épreuves, résultats et chaînes TV sur les sources gratuites ;
  3. publie l'appli à jour sur **GitHub Pages**, à l'adresse `https://<votre-compte>.github.io/jayclem-sports/`.
- Si une étape échoue, **rien n'est publié** : l'ancienne version reste en ligne.
- Tout est gratuit. Il n'y a **aucun compte** dans l'appli : les préférences restent dans chaque téléphone.

## 1. Mettre en ligne (une seule fois)
1. **Créer le dépôt** avec le formulaire proposé par Claude, nom `jayclem-sports`, en **Public**.
   GitHub Pages n'est gratuit que pour un dépôt public. Il ne contient **aucun secret** : seulement le code de l'appli.
2. Claude envoie le code dans le dépôt.
3. **Activer la publication** : dans le dépôt, **Settings** → **Pages** → « Build and deployment » → **Source** : choisir **GitHub Actions**.
4. **Activer les protections** : **Settings** → **Advanced Security** (ou « Code security ») :
   - **Dependabot alerts** et **Dependabot security updates** : activés ;
   - **Secret Protection** / **Push protection** : activés (bloque l'envoi d'une clé par erreur).
5. **Lancer la première collecte** : onglet **Actions** → « Collecter et publier » → **Run workflow**.
   Au bout d'environ 30 minutes, une coche verte apparaît, avec l'adresse de l'appli.

## 2. Installer l'appli sur un téléphone
- **iPhone** : ouvrir l'adresse dans **Safari** → bouton **Partager** → **Sur l'écran d'accueil**.
- **Android** : ouvrir l'adresse dans **Chrome** → menu **⋮** → **Installer l'application** (ou « Ajouter à l'écran d'accueil »).
- **Ordinateur** : dans Chrome ou Edge, cliquer sur l'icône d'installation à droite de la barre d'adresse.

L'appli l'explique aussi elle-même, dans **Mes favoris → Installer l'appli**.

Pour la famille et les amis : **Mes favoris → Partager l'appli → Envoyer à un ami**, ou copier ce message :

> Voici JayClem Sports, une appli gratuite et sans compte pour suivre les matchs, les résultats et les chaînes TV de tes équipes.
> https://jcdejoannis-cpu.github.io/jayclem-sports/
> 1. Installe-la d'abord. iPhone : ouvre le lien dans Safari, bouton Partager, « Sur l'écran d'accueil ». Android : ouvre-le dans Chrome, menu ⋮, « Installer l'application ».
> 2. Ouvre l'appli et touche le cœur de tes équipes.
> Les horaires et les chaînes peuvent changer. Dis-moi si quelque chose ne va pas !

Sur iPhone, il faut installer **avant** de choisir ses favoris : Safari et l'appli installée ne partagent pas leur mémoire.

**Après un changement de logo** : l'iPhone garde l'ancienne icône. Pour voir la nouvelle, noter ses favoris, supprimer l'appli de l'écran d'accueil,
puis la réinstaller et remettre ses favoris. Sur Android, l'icône se met normalement à jour toute seule, parfois après quelques jours.

## 2 ter. Verrouiller la version principale (une seule fois, 2 minutes)
But : que personne, même par erreur, ne puisse modifier l'appli sans passer par une proposition que vous fusionnez.
1. Sur un ordinateur, ouvrir https://github.com/jcdejoannis-cpu/jayclem-sports/settings/rules/new?target=branch
2. **Ruleset Name** : écrire `Protéger main`.
3. **Enforcement status** : choisir **Active** (au lieu de Disabled).
4. **Target branches** → **Add target** → **Include default branch**.
5. Dans la liste des règles, laisser cochés **Restrict deletions** et **Block force pushes**, et cocher **Require a pull request before merging**.
   Laisser **Required approvals** à **0** (sinon vous ne pourriez plus fusionner seul).
6. Tout en bas : **Create**.

Le robot et les fusions continuent comme avant.

## 2 bis. S'en servir (à envoyer à la famille et aux amis)
1. **Au premier lancement**, l'appli s'ouvre sur « Mes favoris » : cherchez vos équipes et touchez leur cœur, puis touchez « Agenda ».
   Pour trouver les clubs près de chez vous, tapez le nom de la ville (« Gap », « Embrun »…).
2. **Le cœur** à côté d'une équipe, d'un athlète ou d'une compétition l'ajoute à « Mes favoris ». Le toucher encore l'enlève.
3. **Agenda** (premier écran) et **Résultats** montrent vos favoris. Les boutons du haut n'en gardent qu'un seul.
   Dans les Résultats, un **petit classement** de vos équipes et de vos athlètes (biathlon, ski, cyclocross, F1) s'affiche en premier ; « Classement complet » ouvre le tableau entier.
   Le bouton **+**, en haut à côté du soleil ou de la lune, montre autre chose : un sport entier, tous les sports, ou l'ajout d'un favori. La **croix** ramène à vos favoris.
   Sans favori, tout est montré. **Mes favoris** résume chacun d'eux : forme, prochain match, dernier résultat.
4. **« Ajouter à mon programme »**, sous un match ou une course, le met dans l'onglet **Programme** : votre liste à regarder, dans l'ordre des dates, avec
   les chaînes. Le bouton devient « Dans mon programme » ; le toucher encore (ou « Retirer » dans Programme) l'enlève. Après le match, le résultat y reste une semaine.
   Dans Programme, **« Mon calendrier »** met le match dans le calendrier du téléphone. Sur iPhone, une petite fenêtre s'ouvre d'abord :
   touchez **« Ouvrir le calendrier »** (Safari prend le relais), ou « Partager le fichier ».
   **« Suivre dans mon calendrier »**, sur la fiche d'une équipe, y met **tous ses matchs** d'un coup ; les horaires et les scores se mettent à jour
   tout seuls (en quelques heures, parfois une journée).
   - iPhone, iPad, Mac : touchez **« S'abonner »**, puis confirmez. Pour arrêter : dans Calendrier → **Calendriers** → **ⓘ** à côté de l'équipe →
     **Se désabonner** (ou Supprimer le calendrier).
   - Android : l'abonnement se fait une seule fois **depuis un ordinateur**, dans Google Agenda ; les matchs arrivent ensuite sur le téléphone.
     Pour arrêter : Google Agenda sur ordinateur → paramètres de cet agenda → **Se désabonner**.
5. **Chaînes TV** : elles viennent d'un tableau par compétition, vérifié le 24/12/2026, pas du programme du jour. « Certains matchs » : la chaîne n'en montre qu'une partie,
   regarde son programme. « À vérifier » : les droits ne sont pas confirmés. Ce tableau est à revoir chaque été.

Vos choix restent sur votre téléphone. Il n'y a ni compte, ni publicité, ni suivi. Si vous changez de téléphone, il faut refaire vos choix.

## 3. Ajouter la clé football-data.org (gratuite) : toute la Ligue 1
Sans cette clé, l'appli ne montre que quelques matchs de Ligue 1. Avec elle, elle montre la saison complète (heures et résultats).

1. **Créer un compte gratuit**
   - Aller sur https://www.football-data.org/client/register.
   - Remplir le nom et l'e-mail, et choisir l'offre **Free**.
   - La clé arrive par e-mail : une suite de lettres et de chiffres.
2. **Ranger la clé dans GitHub**
   - Une clé ne s'écrit **jamais** dans un message, dans le code ni dans un fichier.
   - Dans le dépôt, ouvrir **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
   - **Name** : `FOOTBALL_DATA_KEY`.
   - **Secret** : coller la clé reçue.
   - Cliquer **Add secret**.
3. **Relancer le robot**
   - Onglet **Actions** → « Collecter et publier » → **Run workflow**.
   - Au bout d'environ 30 minutes, la Ligue 1 est complète.

Si la clé est refusée, le journal du robot l'indique (« clé refusée — vérifier le secret FOOTBALL_DATA_KEY »), et l'appli
continue avec les données de TheSportsDB.


## 3 bis. API-Sports : essayé, pas utilisé
L'offre gratuite d'API-Sports ne donne que les anciennes saisons (2022 à 2024) : elle ne sert donc pas. Le secret
`APISPORTS_KEY` a été supprimé de GitHub par le propriétaire le 18/12/2026, et le robot ne le demande plus.

Autre clé possible plus tard, à ranger de la même façon : `THESPORTSDB_KEY` (clé personnelle TheSportsDB, payante).

## 4. Si quelque chose ne va pas
- **Croix rouge dans l'onglet Actions** : la collecte ou les tests ont échoué. L'appli reste en ligne avec les données
  précédentes. Demander à Claude de regarder.
- **Le robot s'arrête après 60 jours** sans modification du dépôt (règle de GitHub). Un mail prévient : il suffit de
  cliquer sur **Enable workflow** dans l'onglet Actions. Fusionner une proposition au moins tous les deux mois évite cet arrêt.
- **« Ces données datent du… »** en haut de l'appli : téléphone hors connexion, ou robot arrêté depuis plus de 2 jours.
- **Une fois par an**, demander à Claude : les calendriers rallye, moto et motocross (novembre-décembre), les heures des championnats de cyclocross (décembre), les scores du XV de France (juillet et novembre) et les chaînes TV (juillet-août). Le reste suit tout seul.
- **Dates « à confirmer »** : certaines épreuves viennent d'un calendrier saisi à la main ; elles sont signalées dans l'appli.

## 5. Vérifier en local (pour Claude)
```bash
pip install --require-hashes -r collector/requirements.lock
python collector/build.py --offline
python -m pytest collector/tests
node outils/verifier_appli.js
```
