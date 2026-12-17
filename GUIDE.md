# JayClem Sports — guide de mise en ligne et d'utilisation

Ce guide est écrit pour quelqu'un qui ne code pas. Chaque étape se fait dans le navigateur, sur github.com.

## Comment ça marche
- Le code de l'appli est rangé dans un **dépôt GitHub** (`jayclem-sports`).
- Toutes les **3 heures**, un robot de GitHub (« GitHub Actions ») :
  1. vérifie le code (96 tests) ;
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
   Au bout de 2 à 5 minutes, une coche verte apparaît, avec l'adresse de l'appli.

## 2. Installer l'appli sur un téléphone
- **iPhone** : ouvrir l'adresse dans **Safari** → bouton **Partager** → **Sur l'écran d'accueil**.
- **Android** : ouvrir l'adresse dans **Chrome** → menu **⋮** → **Installer l'application** (ou « Ajouter à l'écran d'accueil »).
- **Ordinateur** : dans Chrome ou Edge, cliquer sur l'icône d'installation à droite de la barre d'adresse.

Pour la famille et les amis : il suffit de leur **envoyer l'adresse**.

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
   - Au bout d'environ 15 minutes, la Ligue 1 est complète.

Si la clé est refusée, le journal du robot l'indique (« clé refusée — vérifier le secret FOOTBALL_DATA_KEY »), et l'appli
continue avec les données de TheSportsDB.


## 3 bis. Ajouter la clé API-Sports (gratuite) : hockey, hand, Pro D2
Elle sert pour la Ligue Magnus, la Starligue, le hand féminin et la Pro D2, qu'aucune source gratuite sans clé ne donne bien.
L'offre gratuite permet 100 requêtes par jour et par sport ; le robot en utilise beaucoup moins.

1. **Créer un compte gratuit**
   - Aller sur https://dashboard.api-football.com/register (le même compte sert pour tous les sports d'API-Sports).
   - Remplir l'e-mail et un mot de passe, puis confirmer l'e-mail reçu. L'offre gratuite est choisie d'office : ne donner
     **aucune** carte bancaire.
   - Dans le tableau de bord, menu **Account** → **My Access** : la clé est affichée (une suite de lettres et de chiffres).
2. **Ranger la clé dans GitHub**, comme à la section 3 : **Name** `APISPORTS_KEY`, **Secret** la clé copiée.
3. **Prévenir Claude** : il vérifie que l'offre gratuite donne bien la saison en cours, puis branche cette source.

Autre clé possible plus tard, à ranger de la même façon : `THESPORTSDB_KEY` (clé personnelle TheSportsDB, payante).

## 4. Si quelque chose ne va pas
- **Croix rouge dans l'onglet Actions** : la collecte ou les tests ont échoué. L'appli reste en ligne avec les données
  précédentes. Demander à Claude de regarder.
- **Le robot s'arrête après 60 jours** sans modification du dépôt (règle de GitHub). Un mail prévient : il suffit de
  cliquer sur **Enable workflow** dans l'onglet Actions.
- **Dates « à confirmer »** : certaines épreuves viennent d'un calendrier saisi à la main ; elles sont signalées dans l'appli.

## 5. Vérifier en local (pour Claude)
```bash
pip install --require-hashes -r collector/requirements.lock
python collector/build.py --offline
python -m pytest collector/tests
node outils/verifier_appli.js
```
