# PLAN — JayClem Sports

> Plan validé le 16/12/2026. Il est mis à jour à chaque étape, en même temps que `CLAUDE.md`.

## 1. Objectif

**JayClem Sports** (anciennement « Mes Matchs ») est une appli mobile installable par un simple lien, sur iPhone, Android et ordinateur. Elle est partagée avec la famille, puis avec des amis.

Elle affiche :
- **Les matchs et épreuves à venir**, aussi loin que les sources le permettent.
- **Les résultats des 6 derniers mois**, avec une **analyse automatique des 3 derniers matchs** ou des 3 dernières courses.
- **Les sports suivants** :
  - sports d'équipe : football, handball, hockey sur glace, rugby ;
  - cyclisme : route et cyclocross UCI ;
  - ski : alpin et biathlon d'abord, puis nordique et freestyle ;
  - natation internationale ;
  - sport automobile : F1 et rallye WRC ;
  - moto : MotoGP, Moto2, Moto3 ; motocross : Mondial MXGP et MX2, Championnat de France Élite.
- **Pour chaque événement, les chaînes TV** : gratuites ou payantes, avec un lien « Regarder ».
- **Des filtres** :
  - Hommes / Femmes / Tous ;
  - Domicile / Extérieur pour les sports d'équipe ;
  - En France / À l'étranger pour les épreuves.
- **Les clubs pros et locaux d'une ville.** On les trouve en tapant le nom de la ville dans la recherche (plus de GPS ni de réglage de ville depuis le 24/12).
- **Mes favoris** : mes équipes, mes athlètes et mes compétitions, montrés en premier partout. La liste est enregistrée sur le téléphone, sans compte.

L'utilisateur ne code pas : tout est expliqué en français simple. Le nom **JayClem Sports** a été choisi le 16/12. Aucune appli homonyme n'a été trouvée, mais il faudra vérifier la marque avant une diffusion large.

## 2. Décisions et leurs raisons

| Décision | Raison |
|---|---|
| PWA installable par un lien, sans passer par les stores | Elle marche sur iPhone et Android, se partage avec un simple lien et ne coûte rien. |
| Collecte toutes les 3 h par GitHub Actions, qui produit des fichiers JSON publiés sur GitHub Pages | C'est gratuit, les clés d'accès restent secrètes, et les sites des fédérations bloquent les appels directs depuis un navigateur. |
| Données gratuites d'abord ; API-Sports (payant) prêt mais désactivé | Aucun coût au départ. Passer au payant ne demande qu'un réglage dans `config.yaml` et l'ajout d'une clé secrète. |
| Pas de compte ; les favoris restent sur le téléphone | C'est plus simple, et aucune donnée personnelle n'est stockée sur un serveur. |
| Ni position GPS ni ville enregistrée (24/12/2026) | Moins de réglages et moins de données personnelles ; la recherche trouve les clubs par ville. |
| Réseaux sociaux : un simple lien « Voir les actus du club », sans lecture automatique | Il faut être connecté pour les lire, les conditions de Meta et de X l'interdisent, et le texte libre est peu fiable. |
| Design A2 « Panneau de score » : mode sombre, cases pour les heures et les scores, accent rouge brique | Choisi par l'utilisateur parmi 4 maquettes. |
| Analyse automatique calculée sans IA | Elle est gratuite, prévisible et vérifiable par des tests. |
| Matchs à venir sans limite de date ; résultats sur 6 mois (183 jours) | Demande de l'utilisateur. |
| Chaînes TV sous forme de liste, chacune avec gratuit/payant et un lien https | Un match peut passer sur plusieurs chaînes (demande de l'utilisateur). |
| Registre `sports.yaml`, un fichier de données par sport et un petit `index.json` | Avec 9 sports, l'appli ne charge que ce qu'on suit et reste légère. |
| 4 onglets (Agenda, Programme, Résultats, Mes favoris ; Accueil supprimé le 24/12) ; le classement passe dans des fiches | Le parcours reste fluide malgré le nombre de sports. |
| Premier lancement en une question qu'on peut passer | L'appli est personnalisée dès le départ. |
| Modèle de données `Evenement` avec un type `match` ou `epreuve` | Une épreuve n'a ni domicile ni extérieur : elle a des étapes et un classement. |
| Épreuves : filtre En France / À l'étranger, résultats « podium + Français », athlètes favoris | Choix de l'utilisateur. |
| Ski : alpin et biathlon d'abord, puis nordique et freestyle | Choix de l'utilisateur, pour une première version plus légère. |
| Genre « mixte » pour le sport automobile | Les catégories sont ouvertes aux hommes et aux femmes. |
| Moto : MotoGP + Moto2 + Moto3 ; motocross : MXGP + MX2 + Élite (17/12) | Choix de l'utilisateur avant la mise en ligne. Une épreuve par catégorie et par Grand Prix, car chaque course a son heure, ses chaînes et son podium. Équipe de France = « pilotes français », comme la F1. |
| Icônes SVG dessinées sur mesure, toujours accompagnées d'un texte, jamais d'emojis | Règles de design de l'utilisateur, pour un style qui ne fasse pas « généré par IA ». |
| Toute donnée externe est validée ; affichage avec `textContent` uniquement ; CSP stricte | Empêche l'injection de code si une source est piégée. |

## 3. Fichiers concernés

```
CLAUDE.md                 mémoire du projet (but, décisions, règles de sécurité et de design)
PLAN.md                   ce plan
GUIDE.md                  guide pour non-codeur : GitHub, Pages, partage, API-Sports (étape 5)
app/                      PWA en HTML/CSS/JS sans compilation
  index.html, styles.css, app.js
  routeur (#agenda, #resultats, #suivis, #competition-<id>, #equipe-<id>, #athlete-<id>)
  preferences.js          sports, suivis et thème dans localStorage (chaque valeur est contrôlée à la lecture)
  chargement.js           charge index.json, puis seulement les sports affichés
  manifest.json           nom « JayClem Sports », nom court « JayClem »
  sw.js                   fonctionnement hors ligne
  data/index.json         liste des sports, équipes et athlètes connus, dates, tailles
  data/sports/<sport>.json
  data/analyses/<sport>.json
  data/competitions/<id>.json   classements
collector/                collecte en Python (GitHub Actions)
  config.yaml             compétitions suivies et choix du fournisseur pro
  sports.yaml             registre des sports (type, disciplines, filtre de lieu, actif par défaut)
  cities.yaml             villes, coordonnées et autres noms
  clubs.yaml              clubs locaux et liens vers leurs réseaux sociaux
  calendriers/<sport>.yaml   calendrier de référence des grandes épreuves (filet de sécurité)
  tv/broadcasters.yaml    chaînes par compétition (accès, url, confirme)
  validate.py             match() et epreuve() ; GENRES = hommes | femmes | mixte
  analyse.py              analyse des 3 derniers matchs ou courses
  build.py                fusion, validation, puis ecrire_index() et ecrire_sport()
  providers/base.py       interface commune ; User-Agent « JayClemSports-collecteur »
  providers/thesportsdb.py, football_data.py, espn.py, ffhb.py (API-Sports abandonné)
  providers/jolpica_f1.py, ibu_biathlon.py, fis.py, uci.py, world_aquatics.py, calendrier_yaml.py
  providers/federations/  FFF, FFHB, FFHG, FFR, Scorenco
  tests/                  pytest + fixtures (fausses données au format réel)
.github/workflows/update.yml   collecte planifiée et publication sur Pages (permissions minimales)
mockups/                  maquettes (A2 retenue ; maquettes de la refonte à venir)
```

## 4. Étapes numérotées

Chaque étape comporte sa vérification de sécurité.

1. ✅ **`CLAUDE.md`** créé.
   - **À faire :** y reporter le nom JayClem Sports, les nouveaux sports, la refonte et l'architecture par sport.
2. ✅ **Collecte pro** (TheSportsDB et football-data), validation, analyse des 3 derniers matchs, genre, chaînes multiples avec liens, matchs à venir sans limite et 6 mois de résultats. Tous les tests passent.
3. ✅ **Renommage en JayClem Sports**, dans ces fichiers et services :
   - `CLAUDE.md` et le User-Agent du collecteur ;
   - le manifest et le titre de l'appli ;
   - le canevas des maquettes ;
   - plus tard, le dépôt GitHub et l'adresse `<compte>.github.io/jayclem-sports`.
4. ✅ **Sports individuels et nouvelle architecture** (fait le 16/12, 84 tests). Restent les lecteurs FIS, UCI et World Aquatics, qui attendent l'accès réseau (question ouverte 3) :
   1. `sports.yaml` et le modèle `Evenement`, avec `validate.epreuve()` et le genre `mixte`.
   2. `build.py` écrit `index.json` et un fichier par sport. Les tests existants sont adaptés.
   3. Les lecteurs de données, du plus fiable au plus fragile :
      - F1 avec l'API Jolpica ;
      - biathlon avec l'API de l'IBU ;
      - cyclisme sur route, rallye WRC et rugby avec TheSportsDB ;
      - calendriers de référence en YAML ;
      - ski alpin avec la FIS ;
      - cyclocross avec l'UCI ;
      - natation avec World Aquatics.

      Chaque lecteur est testé avec de fausses données, et une donnée piégée doit être rejetée.
   4. Les chaînes TV des nouveaux sports, avec leurs sites ajoutés à la liste des sites autorisés.
5. ✅ **Maquettes de la refonte**, dans le style A2 (validées le 16/12, avec les équipes de France) :
   - le premier lancement ;
   - l'Accueil ;
   - l'Agenda, avec ses filtres à icônes ;
   - les Résultats, avec le podium et l'analyse ;
   - Mes suivis ;
   - une fiche compétition ;
   - une fiche épreuve ;
   - l'icône « JC ».

   **Pause : validation par l'utilisateur.**
6. ✅ **Interface réelle** dans `app/`, avec le routeur, `preferences.js` et `donnees.js` (fait le 16/12 : 65 contrôles navigateur dans `outils/verifier_appli.js`, audit d'accessibilité sans défaut, 91 tests du collecteur).
   - *Sécurité :* CSP stricte, aucun `innerHTML` ni `eval`, liens externes en `noopener noreferrer`.
6 bis. ✅ **Moto et motocross** (fait le 17/12 : 96 tests, 83 contrôles navigateur, axe sans défaut). Calendriers 2027 saisis à la main (« date à confirmer »), chaînes `confirme: false`, deux icônes maison.
   Restent les lecteurs officiels (API MotoGP, mxgp.com, FFM pour l'Élite), qui attendent l'accès réseau (question ouverte 3).
7. ✅ **GPS et favoris** (fait le 17/12 : rayon « près de chez moi » de 60 km par défaut, ville principale, clubs rattachés à leur ville).
   - *Sécurité :* la position ne quitte jamais le téléphone, la saisie est contrôlée, et l'appli marche même si la localisation est refusée.
8. ✅ **Clubs locaux** (fait le 17/12 : 130 tests, 97 contrôles navigateur).
   - Hand : lecteur du site officiel de la FFHB (pro en entier ; amateur pour les clubs à moins de 100 km de Gap : Gap, Champsaur, Embrun, Digne, Manosque, Grenoble).
   - `clubs.yaml` : liens vérifiés à la main ; bouton « Voir les actus du club » ; « Clubs près de chez moi » dans Mes suivis.
   - Foot : la FFF refuse les robots, donc lien seulement. Rugby (FFR) et hockey (FFHG) : à explorer. Site officiel des Rapaces : ajouté le 18/12.
   - *Sécurité :* seuls les blocs JSON des pages sont lus (jamais exécutés), tout passe par `validate.py`, liens https vers les bons sites, aucune lecture des réseaux sociaux, aucune clé.
9. ✅ **Automatisation :** GitHub Actions et Pages, puis `GUIDE.md`. **En ligne le 17/12** : https://jcdejoannis-cpu.github.io/jayclem-sports/ (55 contrôles sur le site publié, rapport `SECURITE.md`).
   - *Sécurité :* permissions minimales, secrets GitHub, scan de secrets.
10. ❌ **Fournisseur API-Sports** : abandonné le 17/12 (offre gratuite limitée aux saisons 2022 à 2024 ; le propriétaire reste gratuit).
    - *Sécurité :* la clé est stockée uniquement en secret GitHub.
11. ✅ **Audit de sécurité avant la mise en ligne** (fait le 18/12, rapport `SECURITE.md`) :
    - recherche de secrets dans l'historique git (gitleaks) ;
    - recherche de `innerHTML` et `eval` ;
    - vérification des dépendances (`pip-audit`) ;
    - vérification de la CSP ;
    - aucune demande de position, aucune préférence envoyée sur le réseau ;
    - accessibilité et contrastes (Lighthouse) ;
    - tests Playwright sur iPhone, Android et ordinateur.
    - ajouté le 18/12 : tests « accès et saisies » (toutes les requêtes en lecture sur le même site, rien de personnel dans les adresses, adresses piégées sans effet) ; e-mail effacé de l'historique ; clé inutile retirée du robot.
12. ✅ **Athlètes et « Favoris »** (18/12, demandes du propriétaire) :
    - listes officielles d'athlètes : FIS (ski alpin), IBU (biathlon, Français), UCI (cyclisme route et cyclocross), World Aquatics (natation) ; tous les Français classés, étrangers de niveau international, juniors compris ;
    - « + Un athlète » : choix du sport, recherche à 2 lettres, filtres Français / Juniors ; fiche athlète avec catégorie, niveau, disciplines ;
    - onglet Résultats : puce « Favoris » (un bloc par suivi : forme, 3 prochains rendez-vous, 5 derniers résultats, « Tout voir ») ;
    - *Sécurité :* liste fermée de champs (`validate.athlete()`), jamais de date de naissance, de club, de photo ni de numéro de licence, personne de moins de 16 ans ; zip FIS lu en mémoire avec tailles limitées ; aucun contournement d'authentification (API de résultats IBU) ; ProCyclingStats écarté (robots interdits).
12 bis. ✅ **Correction du cyclocross** (18/12, demande du propriétaire : « vérifie que j'ai bien tous les résultats et courses à venir ») :
    aucune course de cyclocross n'était publiée (la source n'avait jamais été branchée). Lecteur UCI : calendrier officiel (uci.org)
    + résultats (DataRide) ; Coupe du monde, Mondiaux, championnats d'Europe et de France ; élites, espoirs, juniors ; résultats
    « 30 premiers + tous les Français », tableau dans la fiche épreuve.
    - *Sécurité :* date de naissance, âge, dossard et équipe jetés dès la lecture ; 80 courses au plus par collecte, 1 s entre deux
      requêtes ; robots.txt de uci.org respecté (tout autorisé) ; classement plafonné à 30 lignes par la validation ; course au nom piégé rejetée (testé).
12 ter. ✅ **Audit et parcours « favoris »** (18/12, demande du propriétaire : « balaye mon site… liste de tous mes favoris cliquable »)
    - défauts corrigés : biathlètes « Nom Prénom » dans les résultats, relais en double, équipes masculine / féminine et équipe 1 /
      réserve mélangées, données anciennes présentées comme récentes ;
    - Résultats : Favoris par défaut, rangée cliquable, détail d'un favori (`#favori-<id>`) ; « Tous » = dernière journée par compétition ;
      Accueil : « Mes favoris » (résumés cliquables) ;
    - *Sécurité :* l'adresse `#favori-…` passe par le même filtre que les fiches (lettres, chiffres, `:_.-`) ; la conversion des anciens
      suivis ne touche que des identifiants valides et connus ; rien ne quitte le téléphone.
    - reste (données) : hockey, ski alpin, Mondial de hand, natation, rugby (Six Nations, Pro D2, Élite 1), F1 2027, WRC.
12 quater. ✅ **Hockey et Mondial de hand** (18/12, suite de l'audit) : sources officielles.
    - hockey : site de la FFHG (Ligue Magnus avec son classement, Coupe de France, D1, Élite féminine) ; TheSportsDB en secours ;
    - Mondial de hand 2027 (Allemagne, 13-31 janvier) : site de l'IHF, heures converties depuis l'heure locale, pays en français ;
    - *Sécurité :* lecture seule de pages publiques, champs gardés limités, tailles et nombres de pages plafonnés, tout revalidé.
    - reste : Mondial de hand féminin (décembre 2027, pas encore publié), Mondial de hockey (mai 2027).
13. ✅ **Séparer le ski et le cyclisme, résultats complets** (accord du propriétaire le 18/12, fait le 19/12) : Ski alpin,
    Ski nordique (fond, saut, combiné), Biathlon, Cyclisme sur route, Cyclocross, VTT (XCO / XCC).
    - ski alpin et nordique : site officiel de la FIS (calendrier, courses, 30 premiers + Français), Coupes du monde et Mondiaux ;
    - route : site officiel de l'UCI (classement final des Grands Tours, Monuments, Mondiaux), calendrier de référence pour 2027 ;
    - VTT : UCI (Coupe du monde et Mondiaux, XCO et XCC ; jamais la descente) ;
    - athlètes : liste FIS du ski de fond, classements UCI du VTT, étrangers du biathlon et du nordique tirés des résultats ;
    - appli : 6 sports dans les filtres, Mes suivis, le premier lancement ; anciens réglages convertis une fois ; cache `jayclem-v9` ;
    - *Sécurité :* lecture seule de pages publiques, champs fermés, tailles et nombres de pages plafonnés, courses finies reprises
      et revalidées, conversion des réglages limitée aux anciennes formes exactes.
    - reste : freestyle et snowboard, VTT descente, Coupes d'Europe de ski, Jeux olympiques 2030 (pas encore publiés).
14. 🔄 **Simplifier l'appli** (audit du 21/12, choix du propriétaire « simplifier d'abord ») — vague 1 faite : 15 sports regroupés en
    6 familles dans les filtres, l'Agenda comme les Résultats (`famille` dans `sports.yaml`) ; championnats amateurs éloignés cachés
    partout (bouton pour les voir) ; matchs « à venir » vieux de plus de 3 jours écartés par le robot ; mention « Programme TV à
    vérifier » ; cache `jayclem-v10`. *Sécurité :* familles = liste fermée validée par le collecteur et par l'appli, texte en `textContent`.
    - reste (vague 2) : Ligue des champions, Europa League, Coupe de France, Six Nations, Pro D2 complète, natation, F1 2027, classements ;
      (vague 3) : « Ajouter à mon agenda » (.ics), bloc « Ce soir / ce week-end », premier lancement en une question ;
      Mondial de hand féminin (IHF, dès sa publication). Bloqués : Mondiaux de hockey (iihf.com protégé contre les robots) et Euros de hand (eurohandball.com : données interdites aux robots).
15. ✅ **Foot et rugby : première division seulement** (choix du propriétaire le 21/12) : Ligue 1 (+ son classement), Ligue des champions, Ligue Europa, Coupe de France
    (matchs des clubs de Ligue 1 seulement) ; Top 14 et Champions Cup (clubs de Top 14 seulement). Retirés : Ligue 2, Arkema, Pro D2, Élite 1.
    *Sécurité :* même source (ESPN, déjà autorisée), mêmes contrôles ; le filtre ne fait que supprimer des matchs.
    - reste : classement du Top 14.
16. ✅ **Contenus 2027** (choix du propriétaire le 23/12) : Six Nations 2027 (TheSportsDB), calendrier F1 2027 (ESPN, en attendant Jolpica), natation
    (World Aquatics : Mondiaux, Euros, JO seulement). *Sécurité :* aucun nouveau site ni clé ; tout passe par `validate.py` ; identifiants
    vérifiés avant d'entrer dans une adresse ; nombre de requêtes plafonné ; ni âge, ni photo, ni identifiant de nageur publiés.
    - reste : résultats des Euros de natation, Six Nations féminin, classement du Top 14.
17. ✅ **Recentrer sur les favoris** (23/12, demande du propriétaire : « ça devient une usine à gaz ») :
    - un cœur partout, un seul mot (« Mes favoris »), « Annuler » après un retrait ;
    - Agenda et Résultats : « Mes favoris » par défaut, « Tout » avec les filtres rangés dans une fenêtre ;
    - Accueil : « Ce soir et ce week-end », puis une carte par favori ; plus de personnalisation ; lignes plus légères ;
    - *Sécurité :* aucune nouvelle donnée ni requête ; l'identifiant d'un cœur passe par le même contrôle (`idValide`), 200 favoris au plus.
18. ✅ **Filet de sécurité renforcé** (23/12) : quand un site officiel refuse le robot, les matchs et le classement déjà publiés sont gardés ;
    dates de secours pour la natation. *Sécurité :* tout ce qui est repris repasse par la validation ; aucun refus n'est contourné.
19. ✅ **Un seul favori à la fois** (23/12, demande du propriétaire) : une rangée de boutons dans l'Agenda et les Résultats ; le choix suit d'un
    onglet à l'autre. *Sécurité :* le choix doit être dans mes favoris (déjà contrôlés) ; il n'est ni enregistré ni envoyé.
20. ✅ **« Ajouter à mon agenda »** (23/12, demande du propriétaire) : un fichier de calendrier par événement à venir, préparé par le robot.
    *Sécurité :* textes validés puis échappés (aucun nom ne peut ajouter une ligne au calendrier) ; aucun accès de l'appli au calendrier du téléphone.
21. ✅ **Premier lancement en une question** (23/12) : « Quelles équipes aimez-vous ? », une recherche unique et des propositions près de chez soi.
    *Sécurité :* la saisie est limitée à 40 caractères et comparée aux listes connues, sur le téléphone ; rien n'est envoyé.
22. ✅ **Audit avant partage aux amis** (23/12) : données fraîches dès l'ouverture, textes plus clairs, « Partager cette fiche », mode d'emploi.
    *Sécurité :* rapport refait dans `SECURITE.md` (0 critique, 0 élevée) ; `main` verrouillée le 24/12.
23. ✅ **Retours iPhone** (23/12) : « Ajouter » n'ouvre plus de page blanche (confirmé sur le téléphone du propriétaire) ; chaque favori est toujours visible
    dans l'Agenda et les Résultats.
24. ✅ **« Suivre dans mon calendrier »** (23/12, choix du propriétaire) : un calendrier par équipe, relu tout seul par le téléphone (horaires, scores, reports).
    *Sécurité :* calendriers publics, identiques pour tous, sans donnée personnelle ; textes validés puis échappés ; adresse toujours sur notre site.
    - reste, si demandé : la même chose pour une compétition (F1, MotoGP).
25. ✅ **3 onglets, sans ville, une seule présentation** (24/12, demande du propriétaire) : Accueil supprimé, Agenda en premier écran, cartes dans « Mes favoris » ;
    plus de GPS ni de ville ; listes sans bandeau, avec la date et l'heure dans la case ; sans favori, tout est montré.
    En haut de l'Agenda et des Résultats : une seule rangée (« Mes favoris », chaque favori, puis « + » pour voir un sport ou ajouter un favori).
26. ✅ **Classements** (24/12, demande du propriétaire) : petit classement de ses équipes en haut des Résultats, classement entier dans les fiches ; onglet masqué
    s'il n'y a rien. D'abord les sports d'équipe (hand jusqu'à Gap Handball, Top 14, coupes d'Europe, Ligue des nations, hockey féminin), puis les Coupes du monde de biathlon, ski et cyclocross
    (boutons Femmes / Hommes, 30 premiers et tous les Français). Rien de gratuit pour la moto, le motocross, le rallye et le VTT.
    Bouton « + » déplacé en haut, à côté du choix sombre / clair.
    *Sécurité :* classements contrôlés par le robot puis par l'appli, écrits en texte seul ; aucun nouveau site, aucune clé ; ni date de naissance ni licence publiées.
27. ✅ **Mes favoris simplifié** (24/12, demande du propriétaire) : plus de choix des sports ; premier écran fusionné avec cet onglet ; une seule recherche.
    *Sécurité :* encore moins de données gardées (favoris et thème) ; ce qui est tapé reste sur le téléphone, limité à 40 caractères.
28. ✅ **Courses manquantes** (24/12, trouvé en préparant la suite) : ski, biathlon et VTT n'avaient qu'une petite partie de leurs courses. Trois causes corrigées
    (anti-doublon trop sévère, courses sans heure, Tour de Ski), et une course annulée est maintenant écrite comme telle.
    *Sécurité :* aucun nouveau site ni clé ; dates lues par format strict, une date invalide écarte la course.
29. ✅ **Partage avec les amis** (24/12, choix du propriétaire) : « Installer l'appli » (étapes iPhone, bouton Android), « Envoyer à un ami », « À propos »,
    aperçu du lien dans les messages, message prêt à copier et verrouillage de `main` expliqués dans `GUIDE.md`.
    *Sécurité :* seule l'adresse est partagée ; `main` verrouillée par le propriétaire (24/12).
30. ✅ **Logo « Élan » et couleurs « Nuit et citron »** (24/12, choix du propriétaire) : nom complet dans l'icône et en haut de l'appli, image d'aperçu du lien.
    *Sécurité :* images et tracés faits ici, aucune ressource extérieure ; contrastes vérifiés dans les deux modes.
31. ✅ **Lignes plus claires** (24/12, demande du propriétaire) : dessins de sport pleins et plus parlants, nom du sport en bleu, mois toujours écrit, plus d'idées à ajouter dès qu'on a un favori.
32. ✅ **« Mon programme »** (24/12, demande du propriétaire) : 4e onglet avec seulement les matchs et courses choisis par « À voir » ; « Mon calendrier » et « Retirer » sur chaque ligne.
33. ✅ **Courses par équipes du ski** (24/12) : classements des relais et des épreuves par équipes, pays en français (biathlon compris).
34. ✅ **Heures du saut et du combiné nordique** (24/12) : lues dans le programme officiel de la FIS, Tournée des 4 Tremplins comprise.
35. ✅ **Chaînes TV vérifiées** (24/12) : tableau revu compétition par compétition, fausses chaînes retirées, « certains matchs » écrit.
36. ✅ **Appli qui dure** (24/12) : bouton « Ajouter à mon programme » ; cyclisme sur route et Mondiaux de hand automatiques chaque année ; avertissement si les données sont vieilles.
37. ✅ **Motocross 2027 complété** (25/12) : les 20 Grands Prix du Mondial ; entretien mensuel programmé.
38. ✅ **Rallye et moto soignés** (25/12) : noms français, villes, rallyes sur 4 jours. ⏳ Podiums des rallyes : aucune source gratuite trouvée, Wikipédia à étudier.
39. ✅ **Heures du cyclocross** (25/12) : Coupe du monde (site de l'UCI), championnats de France et du monde. ⏳ Motocross, VTT et route encore sans heure.
40. ✅ **Heures de la moto** (25/12) : 22 Grands Prix MotoGP, 14 en Moto2 et Moto3. ⏳ Moto2 et Moto3 sur 8 Grands Prix.
41. ✅ **Sprint du samedi en MotoGP** (25/12), avec podiums ; nationalité des pilotes corrigée.
42. ✅ **Équipes de France oubliées** (25/12) : Euro féminin de hand, Coupes du monde de foot, rugby masculin et féminin, amicaux des Bleues, podiums moto 2026. ⏳ Podiums WRC et motocross, Euro de natation 2026.
43. ✅ **Fiches des compétitions finies** (26/12) : elles s'ouvrent sur les résultats ; secours du Mondial de hand réparé.
44. ✅ **Handball des Bleus et des Bleues** (26/12) : qualifications de l'Euro, matchs amicaux, Tournoi de France de janvier ; chaînes du Mondial revérifiées. ⏳ Chaîne gratuite du Mondial : rien d'annoncé, à revoir les 9 et 13 janvier.
    *Sécurité :* aucun nouveau site ni clé ; matchs saisis à la main contrôlés comme les autres.

## 5. Questions ouvertes

1. **Compte GitHub** : ✅ l'utilisateur en a un (17/12). Le dépôt `jayclem-sports` doit être **public** (Pages gratuit).
2. **Clé football-data.org** (gratuite) : ✅ choisie le 17/12 pour la Ligue 1 (source « complète », passe avant TheSportsDB). Le propriétaire crée la clé et la range en secret GitHub `FOOTBALL_DATA_KEY` (GUIDE.md, section 3).
3. **Réseau de développement** : faut-il autoriser ici les sites suivants pour tester la vraie collecte ?
   - Scorenco ;
   - les sites des clubs ;
   - la FIS, l'UCI, World Aquatics et l'IBU ;
   - l'API MotoGP (`api.motogp.pulselive.com`), mxgp.com et le site de la FFM ;
   - Jolpica.
4. **Chaînes TV 2026-2027** : la liste est à confirmer (tout est noté `confirme: false`).
5. **Compétitions féminines dans TheSportsDB** (Première Ligue, LBE) : leurs noms exacts sont à vérifier à la première collecte réelle.
   ✅ 17/12 : la Première Ligue vient désormais d'ESPN. La LBE (hand) reste sans source gratuite.
8. **Plan B « plusieurs sources »** (17/12, accord du propriétaire) : ✅ **ESPN** en secours gratuit pour le foot et le rugby
   (Ligue 2, Première Ligue, Top 14, Champions Cup, Bleus) ; ❌ **API-Sports** gratuit : saison en cours refusée (seulement 2022 à 2024), abandonné.
   **Décision du propriétaire : rester gratuit.** Le hand et le hockey restent sur TheSportsDB (clé publique) avec le filet.
6. ✅ **Icône « JC »** : validée avec la refonte, intégrée dans `app/icones/`.
7. **Marque « JayClem Sports »** : faut-il la vérifier (INPI ou EUIPO) avant de partager l'appli au-delà de la famille ?
| Suivi des équipes de France (par sport, Hommes / Femmes) ; pour un sport individuel, tous les Français engagés | Demande de l'utilisateur du 16/12 : voir les Bleus en foot, rugby, biathlon… sans devoir ajouter tout le sport |
