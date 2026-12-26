# JayClem Sports — mémoire du projet

> Anciennement « Mes Matchs ». Le plan détaillé est dans `PLAN.md`. Ce fichier et le plan sont mis à jour à chaque étape.

## But
**JayClem Sports** est une appli mobile (une PWA, installable sur iPhone, Android et PC). Elle sert à suivre :
- les **matchs et épreuves à venir** ;
- les **résultats**, avec une analyse automatique.

**Sports couverts :**
- **Sports d'équipe :** football, handball, hockey sur glace et rugby, au niveau pro et dans les clubs locaux.
- **Sports individuels, épreuves internationales :**
  - cyclisme : 3 sports, route (Tour de France, Monuments, Mondiaux…), cyclocross et VTT cross-country (XCO, XCC) ;
  - ski : 3 sports, ski alpin, ski nordique (fond, saut, combiné) et biathlon ; freestyle plus tard ;
  - natation ;
  - sport automobile : F1 et rallye WRC ;
  - moto : MotoGP, Moto2 et Moto3 (« Moto GP ») ; motocross : Mondial MXGP et MX2, Championnat de France Élite (MX1, MX2).

Pour chaque événement, l'appli indique les **chaînes TV** : gratuites ou payantes, avec un lien « Regarder ».

**Filtres disponibles :**
- Hommes, Femmes ou les deux ;
- En France / À l'étranger pour les épreuves ;
- sport ou famille de sports.

L'utilisateur choisit ses **favoris** (équipes, athlètes, compétitions). Ils sont enregistrés sur le téléphone et passent en premier partout.

**Utilisateurs :** le propriétaire, qui ne code pas, sa famille, puis des amis. Tout doit être expliqué en français simple.

## Décisions prises
| Sujet | Décision |
|---|---|
| Nom | **JayClem Sports** (nom court « JayClem »), choisi le 16/12/2026. Aucun homonyme trouvé ; marque à vérifier avant une diffusion large. Dépôt public `jcdejoannis-cpu/jayclem-sports`, adresse `https://jcdejoannis-cpu.github.io/jayclem-sports/` |
| Plateforme | PWA (lien web, puis « Ajouter à l'écran d'accueil »), sans passer par les stores |
| Hébergement | GitHub Pages (gratuit). La collecte est planifiée par GitHub Actions toutes les 3 h |
| Comptes | **Aucun** dans la v1. Les préférences sont dans le localStorage du téléphone. Des comptes pourront venir plus tard (voir Sécurité) |
| Sports | Foot, hand, hockey et rugby (sports d'équipe) ; cyclisme sur route, cyclocross, VTT, ski alpin, ski nordique, biathlon, natation, F1, WRC, moto (MotoGP, Moto2, Moto3) et motocross (MXGP, MX2, Élite) (épreuves) |
| Ski et cyclisme séparés (19/12/2026, étape 13) | Choix du propriétaire : **3 sports de ski** (`ski_alpin`, `ski_nordique` = fond + saut + combiné, `biathlon`) et **3 de cyclisme** (`cyclisme_route`, `cyclocross`, `vtt` = XCO et XCC seulement). Résultats « 30 premiers + Français » ; Coupes du monde et Mondiaux (+ World Tour, Monuments, Grands Tours pour la route). Les anciens réglages « ski » / « cyclisme » (sports, `edf-ski-f`, `ski:<athlète>`) sont **convertis une fois** sur le téléphone : un athlète suivi garde son suivi dans chaque nouveau sport où il figure |
| Ville (supprimée le 24/12/2026, étape 24) | Choix du propriétaire : **plus de ville, de rayon ni de GPS** dans l'appli. Pour trouver les clubs du coin : taper « Gap » ou « Embrun » dans la recherche d'équipe ; les clubs sans calendrier (`clubsSansCalendrier`) y sont avec un lien « Actus ». Une ville déjà enregistrée est effacée du téléphone à l'ouverture |
| Données | **Gratuites uniquement** (choix du propriétaire, 17/12/2026) : football-data, ESPN, TheSportsDB (clé publique), Jolpica, calendriers. Pas de clé payante pour l'instant |
| Réseaux sociaux | **Pas de lecture automatique**. Seulement un lien « Voir les actus du club » (`collector/clubs.yaml`) |
| Clubs locaux (17/12/2026) | Hand : **automatique** via le site officiel de la FFHB, pour les clubs de la **zone locale** (`ffhb_zone` dans `config.yaml` : 100 km autour de Gap ; les favoris restent sur le téléphone, le robot ne les connaît pas). Équipes seniors seulement. Foot : la FFF refuse les robots (403) → lien seulement. Hockey : site officiel de la FFHG (Magnus, Coupe de France, D1, Élite féminine). Rugby : liens seulement pour l’instant. Liens des clubs vérifiés à la main dans `clubs.yaml` |
| Direction visuelle | **A2 « Panneau de score »** : mode sombre par défaut, heures et scores dans des cases, accent **« Nuit et citron »** (étape 29 ; rouge brique avant) ; plus de bandeau par journée depuis le 24/12 |
| **Logo « Élan » et couleurs** (24/12/2026, étape 29) | Choix du propriétaire : nom complet JAYCLEM SPORTS, lettres penchées et traits de vitesse, bleu nuit `#0c1a40`, blanc, citron `#dcff3c`. Dans l'appli, l'accent est **citron en mode sombre, bleu nuit `#17308a` en mode clair** (le citron est illisible sur du blanc). Un message d'erreur garde le rouge (`--alerte`) ; « Payant » n'est plus en couleur d'accent. Logo en tracés (`js/logo.js`), dessins d'origine dans `mockups/logo/` |
| Navigation (24/12/2026, étapes 24 et 31) | **4 onglets** : **Agenda** (premier écran), **Programme** (ce qu'on a choisi avec « Ajouter à mon programme »), **Résultats**, **Mes favoris**. L'Accueil est supprimé (la même information était à trois endroits). Le classement est dans les **fiches compétition**, et il existe aussi des fiches équipe et athlète |
| **Mes favoris, écran unique** (24/12/2026, étape 26) | Choix du propriétaire : **plus de choix des sports** (« ça porte à confusion »), et le premier écran est fusionné avec cet onglet (`bienvenue.js` et `choisir.js` supprimés). De haut en bas : **une seule recherche** (équipe, équipe de France, athlète, compétition ; aussi par ville, pays ou sport ; `vues/recherche.js`), les cartes, « Idées à ajouter », Affichage, Mes données. Au **tout premier lancement** seulement, l'appli s'ouvre ici avec « Quelles équipes aimez-vous ? » ; ensuite, toujours sur l'Agenda. `#bienvenue` mène ici. Le réglage `sports` est effacée du téléphone ; le champ `defaut` de l'index ne sert plus à l'appli |
| Tous les sports (étape 26) | « + » propose les 15 sports, les familles et « Tous les sports ». Un sport n'est téléchargé que s'il est regardé (`sportsRegardes()`) ; tous : 150 Ko. Résultats « Tous les sports » : compétitions des 30 derniers jours. Sans favori : tous les sports |
| Horizon | Matchs à venir **sans limite**, affichés par blocs d'un mois. Résultats sur les **6 derniers mois** (183 jours) |
| Analyse | Automatique et **sans IA** : forme, buts, tendance et série sur les 3 derniers matchs. Pour les athlètes, places et tendance sur les 3 dernières courses, calculées sur le téléphone |
| Épreuves | Filtre **En France / À l'étranger** ; résultats **podium + Français** (**30 premiers + Français** pour le cyclocross, puis tous les sports à l’étape 13) ; suivi des **athlètes favoris** |
| Genre | `hommes`, `femmes` ou `mixte` (sport automobile). Un événement mixte s'affiche avec tous les filtres |
| Chaînes TV | **Liste** de chaînes par événement, chacune gratuite ou payante, avec un lien https vers son site s'il existe |
| Équipes de France | On peut suivre l'**équipe de France** de chaque sport, Hommes et/ou Femmes (recherche ou idées de « Mes favoris »). Pour un sport individuel, suivre l'équipe de France = suivre **tous les Français engagés**. Leurs matchs apparaissent dans l'Agenda et les Résultats. Identifiant : `edf-<sport>-<h\|f\|m>` |
| Moto et motocross (17/12/2026) | Une épreuve **par catégorie et par Grand Prix** (discipline = catégorie). Genre `mixte`, équipe de France « Pilotes français » (`edf-moto-m`, `edf-motocross-m`), comme la F1 et le WRC (`edf: pilotes` dans `sports.yaml`). Pas de Motocross des Nations ni de WMX pour l'instant |
| Athlètes (18/12/2026) | **Sports individuels seulement** (équipes suivies comme avant). Listes officielles : **tous les Français classés** (niveau national ou mieux) et les **étrangers de niveau international**. Juniors compris, mais **jamais de date de naissance, de club, de photo ni de numéro de licence** ; personne de moins de 16 ans (`athletes.age_min`). Listes relues une fois par jour |
| Cyclocross (18/12/2026) | Sources officielles de l'UCI : **calendrier** des courses à venir (uci.org) et **résultats** (DataRide). Coupe du monde, Mondiaux, championnats d'Europe et de France ; élites, espoirs et juniors. Chaque résultat garde les **30 premiers et tous les Français** |
| Hockey (18/12/2026) | **Site officiel de la FFHG** : Ligue Magnus (et son classement), Coupe de France, Division 1 (amateur), championnat féminin Élite. Noms « Hormadi Anglet » et « Pionniers de Chamonix Mont-Blanc » gardés (suivis inchangés) |
| Mondial de hand (18/12/2026) | **Site officiel de l'IHF** : tous les matchs dont les deux équipes sont connues, phase dans le nom (« – Tour préliminaire, groupe D »), pays en français |
| **Tout tourne autour des favoris** (23/12/2026, étape 17) | Demande du propriétaire (« ça devient une usine à gaz »). Un **cœur** à côté de chaque équipe, compétition et athlète classé ; un seul mot, « **Mes favoris** » (plus de « suivis » à l'écran ; `#suivis`, `suivis` et `basculerSuivi` restent les noms du code). Retirer un favori affiche « Annuler ». **Agenda et Résultats ont le même haut** : « Mes favoris » (par défaut dès qu'on en a un) ou « Tout » ; les filtres sont dans une fenêtre « Filtrer », seulement dans « Tout ». Résultats « Mes favoris » = du plus récent au plus ancien, un mois à la fois. **Un seul favori à la fois** (étape 18, demande du propriétaire) : rangée « Tous · Rapaces de Gap · … » sous « Mes favoris », choix commun à l'Agenda et aux Résultats, gardé en mémoire seulement (`favoriChoisi` dans `filtres.js`) ; noms courts `nomCourtSuivi`. **Ne plus ajouter de sport ni de source** tant que le propriétaire ne le demande pas |
| Mon calendrier (23/12/2026, étape 19 ; déplacé à l'étape 31) | Bouton « Mon calendrier » sur chaque ligne de l'onglet Programme (avant : lien « Ajouter » sous chaque date). Le robot prépare **un petit fichier `.ics` par événement** (`collector/agenda.py` → `data/agenda/<id>.ics`) : heure exacte, chaînes TV, rappel 1 h avant ; sans heure publiée = journée entière. Une fois ajouté, l'événement **ne se met pas à jour** tout seul (écrit dans la description). **iPhone, appli installée** : la fenêtre interne affiche une page blanche (vu par le propriétaire le 23/12) → `agendaIphone()` ouvre le fichier dans Safari (`x-safari-https:`, non documenté par Apple) ou le partage |
| Suivre dans mon calendrier (23/12/2026, étape 23) | Choix du propriétaire. Sur la fiche d'une **équipe** (clubs, sélections, équipes de France des sports collectifs) : abonnement à un calendrier `data/agenda/equipes/<id>.ics` (`ecrire_equipes`, `matchs_par_equipe`), relu par le téléphone : matchs à venir, scores, « Reporté : ». Apple : lien `webcal://` ; Google : **seulement depuis un ordinateur** (adresse à copier). Pas de bouton sans match à venir, ni pour les athlètes et les compétitions |
| Mes favoris et listes (24/12/2026) | « Mes favoris » = **une carte par favori** (forme, prochain, dernier, cœur pour retirer), ceux qui jouent bientôt d'abord, puis sports, thème, données. **Sans favori**, Agenda et Résultats montrent tout, avec une invitation : **jamais de page vide** ; le bouton « Mes favoris » arrive avec le premier favori, et le premier cœur touché ne change pas la liste affichée (`changerEcran`). Les anciens liens `#favori-<id>` mènent à la fiche |
| Résultats « Tous » / un sport (18/12/2026) | **La dernière journée de chaque compétition** (3 lignes au plus depuis le 23/12, lien vers la fiche pour tout voir). Championnats amateurs : seulement les matchs des clubs suivis. (Avant : 74 écrans de téléphone) |
| Équipes masculines et féminines (18/12/2026) | Un club a souvent le même nom pour les deux : l'identifiant d'une équipe **féminine finit par `-f`** (`foot:marseille-f`). Les anciens suivis qui ne désignaient qu'une équipe féminine sont convertis une fois au démarrage |
| Équipes réserves (18/12/2026) | Hand amateur (FFHB) : un club présent dans deux championnats du même genre a deux équipes ; celle du plus bas niveau devient « Gap Handball 2 » (`numeroter_reserves`, ordre de `config.yaml`) |
| Données anciennes (18/12/2026) | Quand le dernier résultat a plus de 30 jours : « Dernier résultat connu le 22 septembre. » (forme, résumés, fiche équipe) |
| Familles de sports (21/12/2026, étape 14) | Les filtres montrent **6 familles** (Football ; Hand, hockey, rugby = « Sports d'équipe » ; Cyclisme ; Ski ; Auto-moto ; Natation) au lieu de 15 boutons ; une famille de plusieurs sports ouvre une 2e rangée. Le registre `sports.yaml` donne la `famille` de chaque sport. Les préférences restent une liste de sports (aucune conversion). Sélection de filtre : `tous`, un sport ou `fam:<id>` |
| Championnats amateurs (21/12/2026) | Même règle dans l'**Agenda** et les **Résultats** : seuls les matchs de mes favoris ; bouton « Championnats amateurs » dans les filtres pour tout voir (`amateurUtile` dans `modele.js`) |
| Matchs périmés (21/12/2026) | Un match « à venir » vieux de plus de 3 jours (score jamais publié) est **écarté** par `build.py` (`JOURS_PERIME`), compté dans le journal |
| Chaînes TV (21/12/2026) | Tant que `confirme` est faux, une ligne « Programme TV à vérifier auprès de la chaîne » est affichée, une seule fois en bas de page (étape 17) |
| Chaînes TV vérifiées (24/12/2026, étape 34) | Tableau par compétition, vérifié pour la saison. Chaîne non retrouvée = retirée. « Certains matchs » quand la diffusion est partielle. Pas de guide TV match par match : aucun n'autorise clairement la réutilisation de ses grilles |
| D'une année à l'autre (24/12/2026, étape 35) | Saisons calculées d'après la date partout où une source existe. **Restent à la main** : moto, motocross, chaînes TV (voir « Entretien ») |
| Première division seulement (21/12/2026, étape 15) | Choix du propriétaire pour le **foot et le rugby** : **Ligue 1** et **Top 14**, plus les coupes où jouent leurs clubs (Ligue des champions, Ligue Europa, Coupe de France ; Champions Cup de rugby), **seulement les matchs d'un club de première division** (`seulement_clubs_de_espn` dans `config.yaml`). **Retirés** : Ligue 2, Arkema Première Ligue, Pro D2, Élite 1 féminine. Gardées : les équipes nationales (Ligue des nations H et F, matchs amicaux, Coupe du monde et Six Nations de rugby). Classement de la Ligue 1 (ESPN, saison en cours) ; pas de classement du Top 14 (ESPN ne donne qu'une saison ancienne). Droits TV des coupes non vérifiés (« à vérifier ») |
| **Bandeau du haut** (24/12/2026, étape 24) | Choix du propriétaire (« on s'y perd entre tout et tous ») : **une seule rangée**, commune à l'Agenda et aux Résultats : « ♥ Mes favoris », un bouton par favori, et un « **+** » toujours visible à droite → fenêtre « Voir autre chose » (un sport, plusieurs sports, ajouter un favori). Un sport choisi se place en premier avec une croix, suivi de « Filtrer » (Hommes / Femmes, France / Étranger, amateurs). **Ne plus écrire « Tout » ni « Tous » seuls** à l'écran : dire « Mes favoris », « Tous les sports » |
| **Bouton « + » en haut** (24/12/2026, étape 25) | Choix du propriétaire : dans l'Agenda et les Résultats, « + » est **à côté du choix sombre / clair** (`boutonAutre()` dans `filtres.js`, clé `bouton` rendue par la vue) ; la rangée des favoris prend toute la largeur |
| **Classements** (24/12/2026, étape 25) | Choix du propriétaire : **petit classement en haut des Résultats** (5 lignes autour de mes favoris, une carte par compétition, rangée à faire glisser), puis les résultats ; aussi dans les fiches équipe. Fiche compétition : classement entier, favoris en couleur ; **la rubrique « Classement » n'est pas proposée s'il n'y en a pas** (jamais d'onglet vide). Sports individuels (biathlon, ski, cyclocross) : athlète favori = 5 lignes autour de lui ; équipe de France = ses 5 mieux classés, vraie place ; Coupe du monde favorite = une carte Femmes, une carte Hommes ; fiche compétition = deux boutons **Femmes / Hommes**, ouverts sur le tableau d'un favori. Rien de gratuit trouvé pour moto, motocross, rallye, VTT |
| Architecture des données | Registre `collector/sports.yaml`, **un fichier par sport** et un petit `index.json`. L'appli ne charge que les sports affichés |

## Organisation
```
PLAN.md              plan complet (objectif, décisions, fichiers, étapes, questions ouvertes)
GUIDE.md             mise en ligne et installation, en français simple (pour le propriétaire)
SECURITE.md          rapport de sécurité classé par gravité (à refaire avant chaque grosse mise à jour)
.env.example         noms des clés facultatives, sans valeur
.github/workflows/publier.yml  collecte toutes les 3 h + tests + publication GitHub Pages (actions épinglées sur un SHA)
.github/dependabot.yml         mises à jour hebdomadaires (actions, pip)
app/                 PWA statique (HTML/CSS/JS sans compilation), publiée telle quelle
  index.html           coquille + politique de sécurité du contenu (CSP)
  styles.css           style A2 (thèmes sombre / clair, mobile puis ordinateur ≥ 900 px)
  manifest.json, sw.js installation et mode hors ligne (VERSION à changer à chaque mise à jour du code)
  js/app.js            routeur (#agenda, #resultats, #suivis, #favori-…, #competition-…, #equipe-…, #athlete-…, #epreuve-…)
  js/outils.js         h() (création d'éléments, textContent seulement), icônes, dates à l'heure de Paris, slug
  js/logo.js           le logo avec le nom complet, aux couleurs du thème
  js/pays.js           codes de pays → noms français (« BRN » → « Bahreïn »)
  js/donnees.js        chargement de data/ (index, puis seulement les sports utiles)
  js/modele.js         ce qui se déduit des données : suivis concernés, équipes de France, analyse des athlètes
  js/preferences.js    localStorage contrôlé (sports, favoris, thème)
  js/composants.js     cœurs, lignes d'agenda, chaînes TV, podium, tuiles de forme, feuilles
  js/vues/             agenda, resultats, classements, suivis (écran « Mes favoris »), recherche, partage (installer, envoyer l'adresse), fiches, filtres (rangée du haut, fenêtres « Voir autre chose » et « Filtrer »)
  polices/             Barlow et Barlow Condensed (licence OFL), hébergées ici
  icones/              icônes « Élan » (192, 512, ronde Android, iPhone, onglet « JC ») et image d'aperçu du lien (`elan-partage.png`) ; `LICENCES.txt` (dessins des sports)
  data/              JSON générés par le collecteur (ne pas modifier à la main)
    index.json         sommaire : sports (fichier, nombre, taille), compétitions, équipes et athlètes connus
    sports/<sport>.json      matchs ou épreuves d'un sport (chargé seulement si affiché)
    analyses/<sport>.json    analyses des 3 derniers matchs (sports d'équipe)
    agenda/<id>.ics          un fichier de calendrier par événement à venir
    agenda/equipes/<id>.ics  un calendrier par équipe, relu par le téléphone (abonnement)
    competitions/<id>.json   classements publiés par les sources (`classement: true` dans config.yaml)
    athletes/<sport>.json    athlètes des listes officielles (ski, cyclisme, natation) et, pour le biathlon et le nordique, des 30 premiers des résultats ; chargés seulement à la demande
collector/           collecte en Python (lancée par GitHub Actions)
  config.yaml        compétitions suivies et choix du fournisseur pro
  sports.yaml        registre des sports (type, filtre de lieu, famille, disciplines et catégories autorisées) et liste des familles
  cities.yaml        villes, coordonnées et autres noms
  clubs.yaml         clubs locaux : ville, sport, équipes, liens vérifiés (site, réseaux sociaux, HelloAsso, Score'n'co)
  calendriers/       moto et motocross (saisis à la main) ; route et natation : simple secours
  tv/broadcasters.yaml  chaînes par compétition : accès, url, confirme
  providers/         une source par fichier ; interface commune dans base.py
                     thesportsdb, football_data, espn (secours foot et rugby), ffhb (hand), jolpica_f1 (F1), ibu_biathlon, calendrier,
                     precedent (filet), pays (codes pays) ;
                     uci_resultats (cyclocross, route, VTT : calendrier uci.org + résultats DataRide) ;
                     fis_resultats (ski alpin et nordique : pages calendrier et résultats de la FIS) ;
                     fis_programme (heures du saut et du combiné, dans le programme officiel PDF) ;
                     world_aquatics (natation : grands championnats et résultats) ;
                     ffhg (hockey : site de la FFHG) ; ihf (Mondial de hand : site de l'IHF) ;
                     athletes_fis (alpin et ski de fond), athletes_ibu, athletes_uci, athletes_natation (listes d'athlètes ; socle athletes_commun)
  validate.py        validation et nettoyage de toutes les données entrantes
  agenda.py          fichiers de calendrier (.ics) : « Ajouter à mon agenda » et « Suivre dans mon calendrier »
  analyse.py         analyse des 3 derniers matchs de chaque équipe
  build.py           fusionne, valide, puis écrit app/data/*.json
  tests/             pytest (fausses données dans fixtures/)
outils/verifier_appli.js  vérification de l'appli dans un navigateur (écrans, sécurité, saisies, hors ligne)
outils/verifier_en_ligne.js  même chose sur l'appli publiée, avec les vraies données (55 contrôles)
mockups/             maquettes (A, B, A1, A2 ; A2 retenue) + Refonte.dc.html (prototype de la refonte) + IconeJC.dc.html
```

## Lancer en local
```bash
pip install --require-hashes -r collector/requirements.lock   # versions figées avec empreintes
python collector/build.py            # collecte -> app/data/*.json
python collector/build.py --offline  # utilise les fausses données de test (sans Internet), datées du 22/12/2026 (DATE_HORS_LIGNE)
python -m pytest collector/tests
python -m http.server -d app 8000    # puis ouvrir http://localhost:8000
node outils/verifier_appli.js        # vérifie l'appli (Playwright, horloge figée au 19/12/2026) : 348 contrôles (lancer d'abord build.py --offline)
node outils/verifier_en_ligne.js https://jcdejoannis-cpu.github.io/jayclem-sports/   # appli publiée : 55 contrôles
```
Clés facultatives, à mettre dans des variables d'environnement et **jamais** dans le code : `FOOTBALL_DATA_KEY`, `THESPORTSDB_KEY`.

## Règles de travail GitHub (règles personnelles du propriétaire, obligatoires)
- **Une branche par fonctionnalité** (`claude/<sujet>`), **jamais de push direct sur `main`**.
  Chaque modification arrive par une **demande de fusion (pull request)** ; c'est le propriétaire qui clique sur « Merge ».
  (Exception passée : les 5 premiers commits du 17/12 ont été poussés sur `main`, avant que ces règles soient connues.)
- **Avant chaque push :** gitleaks (`gitleaks git .` et `gitleaks dir .`), et vérifier qu'aucun `.env` ni aucune donnée
  personnelle (e-mail, nom, téléphone) ne part. **L'envoi est enchaîné à gitleaks** (`gitleaks git . && gitleaks dir . && git push`) :
  une alerte bloque l'envoi. Fausses alertes vérifiées : `.gitleaksignore` (jamais de vraie clé dedans) ; les tests fabriquent leurs
  fausses clés pendant l'exécution.
- **Jamais** de push forcé, ni de changement de visibilité du dépôt, sans accord explicite du propriétaire.
- **Toute nouvelle dépendance** est expliquée au propriétaire avant d'être installée.
- **Nouveau projet :** le dépôt est proposé **privé** et créé seulement avec l'accord du propriétaire. Ici, il est public par choix
  du propriétaire, pour GitHub Pages.

## Règles de sécurité (obligatoires)
- **Aucun secret dans le dépôt.**
  - Les clés vont uniquement dans des variables d'environnement ou les secrets GitHub Actions.
  - `.env` est ignoré par git.
  - Aucune clé dans les JSON publiés ni dans les journaux.
- **Toute donnée externe est hostile.**
  - Elle passe par `collector/validate.py` : schéma, types, listes de valeurs autorisées, longueur maximale.
  - Tout `<`, tout `>` et tout caractère de contrôle est refusé.
  - Un enregistrement invalide est rejeté et noté dans le journal, et la construction continue.
- **Liens externes** (chaînes, réseaux sociaux) :
  - uniquement en `https:`, vers les sites autorisés ;
  - ouverts avec `rel="noopener noreferrer"`.
- **Interface :**
  - le texte s'affiche uniquement avec `textContent` ;
  - **jamais** de `innerHTML`, `eval`, `new Function` ni de gestionnaire d'événement écrit dans le HTML ;
  - une politique de sécurité du contenu stricte (`default-src 'self'`) ;
  - aucune ressource externe.
- **localStorage :** chaque valeur lue est contrôlée (format, longueur, listes de valeurs autorisées). Une valeur invalide est ignorée.
- **Vie privée :**
  - l'appli **ne demande jamais la position** et ne garde aucune ville (étape 24) ; un contrôle le vérifie dans le code.
- **Saisies de l'utilisateur** (recherche d'équipe ou d'athlète) :
  - elles sont comparées aux listes connues et leur longueur est limitée ;
  - rien n'est envoyé à un serveur.
- **Automatisation (GitHub Actions) :**
  - permissions minimales ;
  - actions épinglées sur un SHA ;
  - dépendances figées et suivies par Dependabot ;
  - scan de secrets et blocage des envois de secrets (push protection) activés.
- **Collecte respectueuse :**
  - un délai entre les requêtes ;
  - un User-Agent générique (`JayClemSports-collecteur`) ;
  - le respect de `robots.txt` ;
  - aucune collecte sur les réseaux sociaux.
- **Si des comptes sont ajoutés un jour :**
  - le contrôle d'accès se fait côté serveur, ligne par ligne (par exemple la Row Level Security de Supabase) ;
  - chaque utilisateur ne lit **que** ses propres données ;
  - ce contrôle est testé avant la mise en ligne.
- **Avant chaque mise en ligne :** un audit avec :
  - gitleaks ;
  - une recherche de `innerHTML` et `eval` ;
  - pip-audit ;
  - la vérification de la politique de sécurité du contenu ;
  - la vérification que l'appli ne demande pas la position et n'envoie aucune préférence.

## Règles de design
- **Onglets :** 4 onglets, **Agenda** (à l'ouverture), **Programme**, **Résultats** et **Mes favoris**. Ils sont en barre en bas sur mobile et en barre latérale sur ordinateur.
- **Fiches :**
  - chaque compétition, équipe ou athlète a sa fiche ;
  - une fiche compétition a 2 ou 3 sous-onglets : Calendrier, Résultats, et Classement s'il est publié ;
  - le bouton retour est toujours présent ;
  - chaque fiche a une adresse qu'on peut partager (`#competition-<id>`…).
- **Filtres :**
  - le bouton « + » choisit le sport ; « Filtrer » apparaît quand un sport est choisi ; le filtre en cours est rappelé sous la rangée, avec « Effacer » ;
  - ce sont des icônes SVG dessinées sur mesure, **toujours accompagnées d'un texte** ;
  - Hommes et femmes / Hommes / Femmes ;
  - En France / À l'étranger, pour les épreuves.
- **Listes :** une seule liste continue, **sans bandeau** (choix du propriétaire, 24/12) : la date est dans la case de chaque ligne ; aujourd'hui en couleur, « ce soir » à partir de 18 h.
- **Une ligne par match :**
  - le jour, l'heure et l'icône du sport dans une case (résultat : le jour et le sport, scores en cases à droite) ;
  - « Domicile » / « Extérieur » par rapport à l'équipe favorite, sinon « à <ville> » ;
  - les équipes, avec un « F » pour une équipe féminine ;
  - la compétition ;
  - un cœur à côté de chaque équipe ;
  - les chaînes à la suite, les gratuites d'abord : le nom est le lien, puis Gratuit / Payant **écrit en texte** (les fiches gardent la pastille et « Regarder »).
- **Une ligne par épreuve :**
  - les dates dans une case ;
  - le nom, la discipline et la catégorie ;
  - la ville et le pays ;
  - les chaînes.
- **Résultat d'une épreuve :** un podium en 3 cases, puis la ligne « Français : … ».
- **Thème :** un bouton clair / sombre, dont le choix est mémorisé. Le mode sombre est le défaut.
- **Accessibilité :**
  - contrastes conformes à la norme d'accessibilité WCAG AA ;
  - boutons d'au moins 44 px ;
  - respect de `prefers-reduced-motion`.
- **Interdits :**
  - les dégradés violets ;
  - les grilles de cartes toutes identiques ;
  - les emojis en guise d'icônes ;
  - les slogans creux ;
  - les ombres et arrondis excessifs.

## Sources de données
- **TheSportsDB** (gratuit, clé publique `123` ; « 3 » ne marchait plus le 17/12/2026) :
  - Ligue 1, Ligue 2, Starligue, Ligue Magnus, compétitions féminines ;
  - rugby, cyclisme sur route, ski alpin et WRC (noms de ligues « à vérifier » à la première vraie collecte) ;
  - `eventsseason.php` couvre la saison en cours et la précédente.
  - **Constat de la 1re vraie collecte (17/12/2026)** : environ 30 requêtes/minute au plus (erreur 429 ; remesuré à 13 le 25/12) → 2,5 s entre deux
    requêtes ; après un refus, jusqu'à 3 nouveaux essais (pauses de 20, 40, 60 s ; 15 min d'attente au plus par source et par collecte). La recherche de ligues sans pays ne renvoie que le début de la liste :
    les compétitions internationales doivent avoir un `thesportsdb_id` dans `config.yaml` (confirmés : MotoGP 4407,
    Moto2 4436, Moto3 4437, MXGP 4587, WRC 4409, Six Nations 4714, UCI World Tour 4465). Absents de la liste France :
    D1 Arkema (Première Ligue), LBE (hand féminin), Élite 1 féminine (rugby). Quand une ligue est introuvable, le journal
    donne les noms réellement publiés.
- **football-data.org** (gratuit avec clé, secret GitHub `FOOTBALL_DATA_KEY`) : **source principale de la Ligue 1**
  (saison complète, 10 requêtes/min, 6,5 s entre deux requêtes). Elle passe **avant** TheSportsDB et elle est « complète » : quand elle
  répond, `build.py` saute la Ligue 1 chez les autres sources (sauf le calendrier de référence). Sans clé ou en panne,
  TheSportsDB reprend. Les noms courts sont ramenés aux noms TheSportsDB (« PSG » → « Paris Saint-Germain », « Olympique Lyon » → « Lyon »…,
  table `NOMS`) pour garder les mêmes fiches équipe. **Active depuis le 17/12/2026** : 306 matchs de Ligue 1 (126 joués, 180 à venir),
  547 événements au total.
- **ESPN** (`site.api.espn.com`, gratuit, sans clé, **non officiel**, ajouté le 17/12/2026) : source « complète » du foot et du
  rugby, placée **après football-data et avant TheSportsDB** (qui n'est plus sollicité pour ces compétitions, donc moins de refus 429).
  Une requête par compétition et par année civile (`scoreboard?dates=AAAA&limit=1000` ; une plage de jours répond 400).
  Champ `espn` dans `config.yaml` : Ligue 1 (secours de football-data, et son **classement** : `apis/v2/sports/soccer/fra.1/standings`, vérifié « saison en cours »), Ligue des champions, Ligue Europa, Coupe de France, Ligue des nations (H et F),
  matchs amicaux, Top 14, Champions Cup, Six Nations, Coupe du monde de rugby. `seulement_clubs_de_espn: <chemin>` (étape 15) : seulement les matchs où joue un club de cette compétition (ses noms viennent de son calendrier ESPN, saison la plus récente seulement : une année civile en mélange deux) ; sans ces clubs, la source est en panne et rien n'est publié. `espn_france_seulement: true` = seulement les
  matchs de la France ; `selections: true` = noms de pays en français. Pas de Pro D2, d'Élite 1, de hand ni de hockey chez ESPN.
  Noms d'équipe ramenés à ceux de TheSportsDB par sport (table `NOMS` : « Lyon » = OL au foot, LOU au rugby).
  1re collecte réelle (conteneur, 17/12) : 999 matchs, 0 rejeté, aucune équipe en double. `robots.txt` d'ESPN n'est pas lisible (refus Akamai).
- **Jolpica** (`api.jolpi.ca`, gratuit, sans clé) : F1 — calendrier avec séances, résultats, classements.
- **biathlonresults.com** (API de l'IBU, non documentée, peut changer) : biathlon — courses, résultats.
  **Le 17/12/2026, elle répond 401 (authentification exigée)** : biathlon sans données réelles tant qu'une autre source n'est pas trouvée.
- **Entretien, une fois par an** : tout le reste suit les saisons tout seul.
  - **entretien mensuel** (depuis le 25/12/2026) : une tâche planifiée se réveille le 3 de chaque mois dans la discussion Claude « Entretien JayClem Sports » (à ne pas archiver) : contrôle du robot, des données, de la sécurité, travail de saison, puis une proposition si besoin ;
  - novembre-décembre : `calendriers/rallye.yaml` (WRC), `moto.yaml` (MotoGP) et `motocross.yaml` (MXGP, Élite) de l'année suivante, avec les `alias` : aucune source gratuite complète (TheSportsDB s'arrête à 15 courses, sans ville) ;
  - décembre : `heures` et `fuseau` de `moto.yaml` (communiqué de motogp.com, 11/12 en 2026) ;
  - décembre : `calendriers/cyclocross.yaml`, heures des élites aux championnats de France et du monde (l'UCI ne les publie pas) ;
  - après chaque fenêtre internationale de rugby (juillet, septembre-novembre) : `calendriers/equipes_de_france.yaml` ;
  - janvier 2027 : adversaire et heure du 10/01 (Tournoi de France), chaîne gratuite pour le Mondial de hand ; février-mars : dates exactes des qualifications de l'Euro de hand (même fichier) ;
  - avril-mai : scores du Six Nations féminin si la source ne les donne pas (même fichier) ;
  - octobre 2027 : vérifier que le Mondial féminin de hand (Hongrie, 30/11 au 19/12/2027) est arrivé (IHF, sinon TheSportsDB) ;
  - juillet-août : `tv/broadcasters.yaml` (`jusqu_au` dépassé = « à vérifier » tout seul) et noms des championnats régionaux de hand (`config.yaml`) ;
  - **robot arrêté par GitHub après 60 jours sans modification du dépôt** : fusionner une proposition, ou « Enable workflow ». Ne pas contourner cette règle par une activité artificielle.
  - appli : au-delà de 2 jours sans données fraîches, un avertissement daté s'affiche en haut (`JOURS_ANCIEN`).
  - **sports mécaniques** : `Calendrier.habiller` pose nom français, pays et ville sur la course de la source (même semaine, sinon mot du champ `alias` ;
    ville seulement si même saison), après `validate.py`. Identifiant, heure et podium de la source gardés ; un rallye prend ses 4 jours.
  Une entrée avec `competitions: [motogp, moto2, moto3]` donne une épreuve par catégorie. Le même Grand Prix venu de deux sources
  (même compétition, catégorie et semaine) n'est gardé qu'une fois.
- **Équipes de France** (25/12/2026) : toujours vérifier que Mondial ET Euro existent, hommes ET femmes, pour chaque sport d'équipe (test dédié). `thesportsdb_tours` lit une compétition
  tour par tour (la liste d'une saison s'arrête à 15 matchs) ; `thesportsdb_france_seulement` ne garde que les Bleus et écarte les dates provisoires (plusieurs matchs à la même heure).
  Une compétition lue par tours ne demande plus les listes générales. **Tour 0** = qualifications (même ligue que l'Euro) ou amicaux : compétition à part, relue toute l'année.
  Adversaire pas encore connu : écrire « Hongrie ou Tunisie » (` ou `) ; le match s'affiche, mais ce n'est pas une équipe à suivre, et la source le remplace.
  L'API de l'EHF est interdite aux robots (`/umbraco/` dans robots.txt) : ne pas l'utiliser. TheSportsDB se trompe parfois en rugby (2 scores faux sur 7) :
  ces matchs sont saisis à la main dans `calendriers/equipes_de_france.yaml` (`matchs:`), score vérifié dans deux sources.
- **Rythme et mémoire de TheSportsDB** (25/12/2026) : la clé gratuite bloque 120 s au-delà de 13 nouvelles pages par minute (et non 30) ; à 6,5 s entre deux demandes, aucun blocage. Les courses de moto
  et les tournois finis déjà publiés sont repris de la publication d'avant (`_memoire`), jamais redemandés ; le rattrapage est étalé (`MAX_JOURS`, `MAX_PILOTES` par collecte).
  Nationalités dans `collector/pilotes.yaml` (identifiant TheSportsDB) ; un pilote absent est cherché sur sa fiche. `Precedent` ne reprend jamais la saisie à la main.
- **Sprint de MotoGP et podiums moto** (25/12/2026) : `est_sprint` (`thesportsdb.py`) laisse passer le Sprint, jamais ses qualifications ; clé de doublon à part (`build.py`).
  TheSportsDB met dans chaque résultat le pays de la COURSE, pas celui du pilote : la nation vient de la fiche du pilote (`lookupplayer`, 80 au plus par collecte).
  La clé gratuite ne liste que les 15 premières courses et la dernière : `_jours_manquants` redemande les jours de course passés de nos calendriers (`eventsday`).
- **Heures de la moto** (25/12/2026) : saisies dans `calendriers/moto.yaml` à l'heure du circuit, converties par `heure_utc` (`base.py`). Posées sur une
  course de TheSportsDB seulement si elle est le même jour et sans heure (`Calendrier.habiller`) ; heure inconnue = date seule, jamais devinée.
- **Heures de départ du cyclocross** (25/12/2026, `uci_resultats.py`) : page `www.uci.org/competition-hub/<saison>-uci-cyclo-cross-world-cup/<id>`,
  trouvée chaque saison par `sitemap.xml` ; heures locales converties (pays inconnu = pas d'heure) ; page en panne = heures déjà publiées gardées,
  sinon la manche reste affichée avec son seul jour. À venir : élites seulement ; l'identifiant `uci:c<n>` reste celui des hommes, `-f` pour les femmes.
- **Cyclocross, UCI** (18/12/2026, `providers/uci_resultats.py`, gratuit, sans clé, robots.txt de uci.org : tout autorisé) :
  - **résultats** : DataRide (`dataride.uci.ch/iframe/…`, POST de formulaire) : `GetDisciplineSeasons` (cyclocross = 3) →
    `Competitions/` (filtre `SeasonId`, classe CDM / CM / CC / CN) → `Races/` (une course par catégorie : Men Elite, Women Junior…)
    → `Events/` → `Results/`. DataRide ne liste **que les courses déjà commencées**.
  - **courses à venir** : calendrier du site de l'UCI (`www.uci.org/api/calendar/upcoming?discipline=CRO`, JSON). Une épreuve
    par compétition, genre « mixte », jusqu'à l'arrivée des résultats (même jour déjà vu dans DataRide = pas de doublon).
    Les numéros des deux sites sont différents : le lien se fait par la date.
  - Bloc `uci:` de chaque compétition dans `config.yaml` : discipline, classe UCI, morceau du nom anglais, pays éventuel.
  - Jetés dès la lecture : date de naissance, âge, dossard, équipe. 80 courses lues au plus par collecte (1 s entre deux requêtes).
  - 1re lecture réelle : 26 courses (15 avec résultats : manches 1 à 3, championnats d'Europe ; 11 à venir dont Besançon le 29/12,
    les championnats de France à Quelneuc le 9/01 et les Mondiaux à Ostende le 29/01), 52 s.
- **Ski alpin et nordique, FIS** (19/12/2026, `providers/fis_resultats.py`, gratuit, sans clé ; robots.txt : `/DB` autorisé) :
  ce n'est pas une API. `…/calendar-results.html?sectorcode=AL&seasoncode=2027&categorycode=WC` (étapes de la saison) →
  `general/event-details.html?eventid=…` (courses : raceid, date ISO, discipline, genre W / M / A, annulée ou non) →
  `general/results.html?raceid=…` (on ne lit que le tableau `events-info-results` : rang, nom, nation, temps ou points ; jamais le
  jury, le code FIS ni l'année de naissance). Bloc `fis: {secteurs: [AL | CC | JP | NK], categorie: WC | WSC}` dans `config.yaml`.
  Saison « 2027 » = 2026-2027 (dès juillet) ; la précédente est relue d'avril à octobre. 2 Mo par page, 60 étapes, 120 pages de
  résultats au plus par collecte ; les courses finies déjà publiées sont reprises de la publication précédente.
  Remplace TheSportsDB pour l'alpin (vide). Tests réels du 19/12 : alpin, fond, saut et combiné lus sans rejet.
- **Route et VTT, UCI** (19/12/2026, même lecteur que le cyclocross, `uci_resultats.py`) : DataRide discipline 10 (route) et 7
  (VTT). Bloc `uci:` enrichi : `classe` (une ou plusieurs : 1.UWT, 2.UWT, 1.WWT, 2.WWT, CM, CDM), `nom` (morceaux tous présents),
  `parmi` (l'un des noms), `courses` (« Final Classification » = classement général final d'un Tour), `types` (XCO, XCC),
  `categories`. Route : Tour de France, Giro, Vuelta (et leurs versions femmes) au classement final, les 5 Monuments, Mondiaux
  (course en ligne et contre-la-montre) ; courses à venir de la route : calendrier de référence. VTT : Coupe du monde et Mondiaux
  XCO / XCC (descente, enduro, marathon, éliminateur ignorés), calendrier `uci.org` (`discipline=MTB`). Courses finies déjà
  publiées reprises au lieu d'être relues ; 120 classements au plus par collecte.
- **Hockey, FFHG** (18/12/2026, `providers/ffhg.py`, gratuit, sans clé ; robots.txt : tout autorisé sauf les statistiques
  individuelles) : les pages « Calendrier / Résultats » de `www.hockeyfrance.com` lisent leurs données à l'adresse publique
  `/competitions/wp-admin/admin-ajax.php` (JSON) : `get_competition_by_type?id_type=` (1 Magnus, 2 D1, 5 Coupe de France,
  8 féminin Élite ; une compétition par saison, « saison » 2027 = 2026-2027) → `get_phases?competition_id=` →
  `get_rencontres?competition_id&phase_id&par_page=1000` (heure de Paris, état T = terminé, E = en cours, R = reporté) et
  `get_classementsphase?phase_id=`. Bloc `ffhg: {type: …}` dans `config.yaml`. Source « complète », placée avant TheSportsDB.
  Saison précédente lue aussi jusqu'à fin octobre. 1re lecture réelle : Magnus 264 matchs (classement : Rouen 1er), Coupe de France
  50 (Gap en demi-finale à Rouen le 5/01), D1 240, Élite féminine 138 ; 0 rejet ; 26 s. (Les sites `liguemagnus.com` et
  `hockeynet.fr`, qui servent les mêmes données, ne sont pas utilisés.)
- **Handball international, IHF** (18/12/2026, `providers/ihf.py`, gratuit, sans clé ; robots.txt : `/competitions` autorisé) :
  ce n'est pas une API. Page d'accueil de la compétition → premier jour → liste de tous les jours (`…/matches/AAAA-MM-JJ`) →
  blocs `data-ihf-competitions-match-id` (phase, salle, équipes, score « 33-31 », statut E = fini). L'heure publiée est l'heure
  **locale** marquée à tort « Z » : bloc `ihf: {adresse, fuseau}` dans `config.yaml`. Matchs aux équipes inconnues (« W QF2 »)
  ignorés jusqu'à leur publication. 1re lecture : 52 matchs du Mondial 2027 (France–Koweït le 14/01 à 20 h 30, France–Brésil
  le 16/01 à 18 h, Argentine–France le 18/01 à 20 h 30), 33 s. Le site `handball-wm2027.com` coupe la connexion : pas utilisé.
- **Listes d'athlètes** (18/12/2026, sources officielles, gratuites, sans clé ; bloc `athletes:` de `config.yaml`) :
  - **FIS** (ski alpin, et ski de fond depuis le 19/12 : `CCFP….zip`, distance et sprint) : dernière liste de points, zip de CSV (`assets.fis-ski.com/DB/v2/download/fis-list/ALFP….zip`, repéré
    sur la page « FIS points lists »). Si la liste la plus récente est annoncée mais pas encore en ligne (404, vu le 19/12/2026), la précédente est prise (3 essais au plus). Tous les Français ayant des points, étrangers dans les 100 premiers d'une discipline.
    Zip lu en mémoire, taille limitée, seuls `…com.csv` et `…pts.csv` ouverts. 998 skieurs à la 1re lecture.
  - **IBU** (biathlon) : liste publique du site officiel (`api.biathlonworld.com/content/v1/athletes?nat=FRA`, 20 par page).
    L'API de résultats (biathlonresults.com) exige une authentification : pas de contournement. L'identifiant IBU contient
    la date de naissance : il sert à garder les 19-40 ans, puis il est jeté. Français seulement. 255 biathlètes.
  - **UCI DataRide** (cyclisme, `dataride.uci.ch/iframe/…`, JSON du site de l'UCI) : World Ranking route H/F, Nations' Cup
    juniors, classements cyclocross élite et juniors (identifiants dans `config.yaml`). Français classés + étrangers dans les
    200 premiers. 1 524 cyclistes. Depuis le 19/12 : classements VTT cross-country (élite et juniors, H et F).
  - **Biathlon, saut, combiné** : pas de liste officielle des étrangers ; ceux qui finissent dans les 30 premiers d'une course
    individuelle de la saison s'ajoutent à `athletes/<sport>.json` (`ajouter_athletes_des_resultats` dans `build.py`).
  - **World Aquatics** (natation, `api.worldaquatics.com/fina/rankings/swimming`) : bassin 50 m, 17 épreuves individuelles
    × 2 genres ; 50 premiers mondiaux + 100 premiers Français. Lent (environ 20 requêtes/min, 4 s entre deux) : 8 min. 532 nageurs.
  - **ProCyclingStats écarté** : ses conditions interdisent les robots.
  - Les listes sont **relues une fois par jour** (`relire_heures: 24`) ; entre deux, et si une source est en panne, la liste
    publiée la fois précédente est reprise (le robot télécharge `data/athletes/*.json` dans `precedent/athletes/`) et revalidée.
- **World Aquatics, compétitions** (23/12/2026, `providers/world_aquatics.py`, `api.worldaquatics.com/fina/competitions` et `/events/<uuid>`) :
  choix du propriétaire = **Mondiaux, Euros et JO seulement** (ni Coupe du monde, ni juniors). `world_aquatics:` dans `config.yaml` = nom exact du
  type de compétition. À venir : une épreuve par championnat ; fini : une épreuve par course (finale, puis éliminés des demi-finales et des séries).
  4 s entre deux requêtes, 60 courses au plus par collecte, courses déjà publiées reprises sans être relues. Euros : dates seulement (résultats en 404).
  Tant que les dates propres à la natation ne sont pas publiées, l'appli dit « dates de tous les sports aquatiques » (FFN : bassin du 11 au 18/07/2027).
- **F1, calendrier de l'an prochain** (23/12/2026) : tant que Jolpica ne l'a pas, `jolpica_f1.py` le lit chez ESPN (`racing/f1`), sans résultat, nom sans sponsor.
- **Source « complète » hors fenêtre** (23/12/2026) : si une source « complète » ne donne que des événements trop anciens (Six Nations chez ESPN),
  `build.py` continue avec les sources suivantes. Six Nations 2027 : TheSportsDB, saison « 2027 » (`thesportsdb_saison: annuelle`).
- **À brancher** (bloqué : sites non autorisés par le réseau de ce conteneur) : API MotoGP (`api.motogp.pulselive.com`), mxgp.com et FFM (Élite). Pas de lecture de pages écrite « à l'aveugle ».
- **FFHB** (`www.ffhandball.fr`, site officiel, gratuit, sans clé, robots.txt autorise tout ; ajouté le 17/12/2026) : source
  « complète » du **hand** (Starligue, Proligue, LBE, D2F en entier ; N1 à N3 et championnats de la Ligue Région Sud seulement
  pour les poules où joue un club de la zone locale). Ce n'est pas une API : on lit les blocs JSON des pages
  (`<smartfire-component attributes="{…}">`), jamais le HTML. Chemin : `/competitions/` (redirige vers la saison en cours) →
  liste des compétitions (national, ou `regional/?url_structure=ligue-region-sud-10`) → page de la compétition (poules, équipes,
  journées) → une page par journée (matchs, heure de Paris, scores ; « PE » = pénalité, sans score). Champ `ffhb` dans
  `config.yaml` : début du nom de la compétition, cherché chaque saison (pas d'identifiant à changer). Noms remis en forme
  (« GAP HANDBALL » → « Gap Handball ») et ramenés à ceux de TheSportsDB pour la Starligue (table `NOMS`). Environ 300 pages
  par collecte, une par seconde (5 min). Matchs sans date encore fixée : ignorés. 1re collecte réelle : 1 181 matchs, Gap Handball
  en N3M (prochain match 19/12 contre Draguignan), Embrun, Champsaur, Digne (Honneur), Manosque (Pré-nat. F), Grenoble (N2M).
  Un agenda `.ics` par club existe (`competition-calendar.ffhandball.fr/c-<compétition>/s-<club>.ics`) mais sans score : pas utilisé.
- **Niveau amateur, autres sports :** FFF (`fff.fr`, `api-dofa.fff.fr`) refuse les robots (403) ; FFR pas encore explorée ; FFHG
  branchée le 18/12 (Magnus, Coupe de France, D1, Élite féminine) ; Scorenco : API payante. Liens seulement (`clubs.yaml`).
- **Filet « collecte précédente »** (`providers/precedent.py`) : avant chaque collecte, le robot télécharge les
  `data/sports/*.json` déjà publiés (dossier `precedent/`, ignoré par git). Si une source est en panne pour une compétition
  et qu'aucune autre ne fournit de matchs, ceux de la publication précédente sont repris (et revalidés comme toute donnée
  externe). `python collector/build.py --precedent precedent`. **Depuis le 23/12** : si la source « complète » refuse et que la source de
  secours donne moins de matchs que la publication précédente, les deux sont réunis (matchs frais d'abord, sans doublon), et le
  classement déjà publié est repris (`precedent/competitions/`). Vécu : la FFHG a répondu 403, TheSportsDB a remplacé 264 matchs de
  Ligue Magnus par 17. Ces refus passagers (401, 403) touchent les adresses du robot : **ne jamais les contourner**, attendre le passage suivant.
- **Chaînes TV :** `collector/tv/broadcasters.yaml` : `confirme` + `jusqu_au` (ensuite « à vérifier » tout seul), `partiel`, `jour`, `noms`. **À revérifier chaque été.**

## Format des données
Un fichier par sport : `app/data/sports/<sport>.json` ; sommaire dans `app/data/index.json`.

**Match.** Les champs sont :
- `id`, `sport`, `niveau` (pro | amateur) ;
- **`genre`** (hommes | femmes ; « mixte » est réservé aux épreuves) ;
- `competition`, `competition_id` ;
- `debut` (heure UTC au format ISO) ;
- `domicile`, `exterieur`, `ville_domicile`, `ville_exterieur`, `lieu` ;
- `statut` (a_venir | en_cours | termine | reporte | annule) ;
- `score_domicile`, `score_exterieur` ;
- **`tv`** : une liste de `{chaine, acces (gratuit | payant | inconnu), url (https ou null), confirme, partiel}` ;
- `source`.

Chaque événement a un champ **`type`** = `match` ou `epreuve` (validé par `validate.evenement()`).

**Épreuve** (`validate.epreuve()`), en plus de `id`, `sport`, `niveau`, `genre` (hommes | femmes | mixte),
`competition`, `competition_id`, `debut`, `statut`, `tv`, `source` :
- `nom`, `discipline`, `categorie` (valeurs fermées de `sports.yaml`) ;
- `fin`, `date_confirmee` (faux = « date à confirmer ») ;
- `ville`, `pays` (code à 3 lettres), `en_france` (calculé) ;
- `etapes` : jusqu'à 30 `{numero, date, nom, depart, arrivee, parcours}` (séances d'un Grand Prix, étapes d'un Tour) ;
- `resultat` : `podium` (3 max), `classement` (30 premiers : rang, nom, nation, temps ou écart), `francais` (rang, nom ; tous,
  jusqu'à 30), `leader` — ou null. La fiche épreuve affiche le classement, puis « Les autres Français ».

**Classement** (`validate.classement()`, fichier `competitions/<id>.json`) : `tableaux` de `{titre, lignes: [{rang, nom, nation, equipe, points, joues?}]}`, 12 tableaux au plus (un par poule).
`collecte_le` : date de lecture. Source du classement en panne : le dernier publié est repris (`precedent`), sa date est écrite dans l'appli après 2 jours, et il disparaît après 3 semaines (`CLASSEMENT_PERIME`).
Règles : seulement la saison en cours, jamais avant le premier match, jamais de tableau à trous (une équipe inconnue = pas de classement). **Le nom doit être celui des matchs**, sinon le favori n'est pas reconnu.
Sources : ESPN `apis/v2/…/standings` (foot, rugby ; un tableau par poule, celle de la France pour les Bleus) ; **Top 14** : cette adresse est restée en 2022-23, on lit
`sports.core.api.espn.com/v2/sports/rugby/leagues/270559/seasons/<année de fin>/types/1/groups/1/standings/0` (`espn_classement: central`) ; il peut avoir **une journée de retard** (vu le 24/12) : champ `en_retard`, écrit dans l'appli, points jamais recalculés ; FFHB : bloc `competitions---mini-classement-or-ads`
des pages de journée déjà lues (aucune demande de plus) ; FFHG : `get_classementsphase`, un tableau ou une liste (phase à deux poules).
**Coupes du monde individuelles** : deux tableaux « Femmes » et « Hommes », 30 premiers puis tous les Français (`base.tableau_general()`, 60 lignes au plus). Un genre sans classement : l'autre est publié ; une ligne illisible : dernier classement repris.
- biathlon : `CupResults?CupId=BT<2627>SWRLCP__SWTS` (femmes) et `__SMTS` (hommes) ; `IBUId` contient la date de naissance, jamais publié ;
- ski : `fis-ski.com/DB/<sport>/cup-standings.html?sectorcode=…&seasoncode=<année de fin>&cupcode=WC&disciplinecode=ALL&gendercode=W|M`, colonne « ALL » ; le leader est dans un `<div>` et non un `<a>`, milliers écrits « 1'058 », coureurs sans place ignorés ; de juillet à la première course : pas de classement (jamais celui de l'an passé) ;
- cyclocross : POST DataRide `ObjectRankings/`, classements 415 (femmes) et 414 (hommes) dans `config.yaml` (`uci.classements`) ; vide sans `SeasonId`.
Les athlètes de ces classements rejoignent la recherche pour le biathlon et le ski nordique (`build.ajouter_athletes_des_resultats`).

**Athlète** (`validate.athlete()`, fichier `athletes/<sport>.json`, champs fermés) : `id` (`<sport>:<slug du nom>`, complété par
la nation en cas d'homonyme), `nom`, `sport` (individuel), `nation` (3 lettres), `genre` (hommes | femmes), `categorie`
(senior | junior), `niveau` (international | national), `disciplines` (valeurs de `sports.yaml`). Tout autre champ est jeté.
`index.json` donne pour chaque sport `athletes` (chemin) et `nombre_athletes`, et garde la liste `athletes` tirée des résultats.

**Identifiants de suivi** (téléphone) : équipe `<sport>:<slug>` (féminine : `<sport>:<slug>-f`), athlète `<sport>:<slug>`,
équipe de France `edf-<sport>-<h|f|m>`, compétition `comp:<id>`.

**Analyses :** `app/data/analyses/<sport>.json`, avec une entrée par équipe : forme, buts pour et contre, tendance, série et une phrase.

## Avancement
- [x] Étape 1 : CLAUDE.md
- [x] Étape 2 : collecte pro, validation, genre, chaînes multiples, saison complète, 6 mois de résultats, analyse et tests
- [x] Maquettes A/B, puis A1/A2 : **A2 retenue**
- [x] PLAN.md
- [x] Étape 3 : renommage en JayClem Sports (CLAUDE.md, User-Agent). Le manifest, le titre de l'appli et le dépôt GitHub suivront à leur création
- [x] Étape 4 : sports.yaml, modèle Evenement, un fichier par sport, lecteurs F1 / biathlon / TheSportsDB (rugby, cyclisme, ski alpin, WRC) / calendriers, chaînes TV — 84 tests
  - [x] cyclocross UCI branché le 18/12 (calendrier et résultats)
  - [x] calendriers et résultats FIS, UCI route et VTT branchés le 19/12 (étape 13) ; [ ] reste : World Aquatics (résultats de natation)
- [x] Étape 5 : maquettes de la refonte (canevas « JayClem Sports, maquettes », `mockups/Refonte.dc.html`) — **validées le 16/12/2026**
- [x] Étape 6 : interface réelle dans `app/` (4 onglets, fiches, premier lancement, équipes de France, thème, hors ligne) — 65 contrôles navigateur + audit d'accessibilité axe sans défaut
  - collecte des équipes de France : compétitions internationales dans `config.yaml` (noms TheSportsDB « à vérifier »), équipe « France » repérée (`edf` sur le match), adversaires en français, `equipes_de_france` dans `index.json`, analyses séparées par sport et genre — 91 tests
- [x] Ajout de la moto (MotoGP, Moto2, Moto3) et du motocross (MXGP, MX2, Élite) : registre, calendriers 2027, chaînes, icônes, libellés « séances / manches » — 96 tests, 83 contrôles, axe sans défaut
- [x] Étape 7 : GPS et favoris (17/12/2026) — rayon autour de mes villes (`procheDeMesVilles()` dans `modele.js`, préférence `rayon`), ville principale, 25 villes ajoutées dans `cities.yaml` pour rattacher les clubs (surtout rugby) — 115 tests, 89 contrôles navigateur
- [x] Étape 8 : clubs locaux (17/12/2026) — lecteur FFHB (`providers/ffhb.py`, hand pro et amateur de la zone locale), `clubs.yaml` (liens vérifiés), bouton « Voir les actus du club » sur la fiche équipe, « Clubs près de chez moi » dans Mes favoris, villes Saint-Bonnet-en-Champsaur et Manosque ajoutées — 130 tests, 97 contrôles navigateur
  - [x] site officiel des Rapaces ajouté le 18/12 (https://www.lesrapacesdegap.fr/, donné par le propriétaire)
  - [x] FFHG (hockey) branchée le 18/12 ; [ ] reste : FFR (rugby) à explorer
- [x] Étape 9 : GitHub Actions, Pages et GUIDE.md — **préparés le 17/12** (workflow, Dependabot, dépendances à jour et figées avec empreintes, pip-audit et gitleaks sans alerte, appli testée sous `/jayclem-sports/`). `app/data/` n'est plus dans git (recréé par le robot). **En ligne le 17/12/2026** (Pages et protections activées par le propriétaire ; 55 contrôles sur le site publié)
- [x] Étape 10 : API-Sports — **abandonné le 17/12/2026** : l'offre gratuite ne donne que les saisons 2022 à 2024 (« Free plans do not have access to this season »). Aucun lecteur écrit
- [x] Étape 11 : audit de sécurité complet (18/12/2026, `SECURITE.md`) : 0 critique, 0 élevée, 1 moyenne, 3 faibles (2 corrigées) — 132 tests, 102 contrôles navigateur (dont « accès et saisies », partie 6 quater)
  - **historique réécrit le 18/12** (push forcé autorisé par le propriétaire) : l'e-mail personnel des 3 premiers commits est remplacé
    par l'adresse masquée GitHub. Les empreintes (SHA) des commits de `main` ont changé : une ancienne copie locale doit être reclonée
  - secret `APISPORTS_KEY` supprimé par le propriétaire, retiré du robot ; adresse mal formée (`#%E0`) gérée
  - [ ] reste (propriétaire) : supprimer les anciennes branches `claude/…` fusionnées ; demander au support GitHub d'effacer les copies des demandes de fusion n°1 et n°2
- [x] Étape 12 : athlètes et « Favoris » (18/12/2026) — lecteurs FIS, IBU, UCI, World Aquatics ; `validate.athlete()` (champs
  fermés, aucune date de naissance) ; `athletes/<sport>.json` chargé à la demande ; « + Un athlète » avec choix du sport, recherche
  à 2 lettres, filtres Français / Juniors (50 résultats au plus) ; fiche athlète (catégorie, niveau, disciplines) ; puce
  « Favoris » des Résultats — 144 tests, 119 contrôles navigateur
- [x] Correction cyclocross (18/12/2026) — aucune course de cyclocross n'était publiée (source jamais branchée). Lecteur UCI
  (`uci_resultats.py`), 4 compétitions, résultats « 30 premiers + Français » (champ `classement`), tableau dans la fiche épreuve,
  cache `jayclem-v7` — 152 tests, 126 contrôles navigateur
  - limite : un athlète n'a de résultats que si une source publie le classement complet de la course (podium + Français)
  - [ ] reste : nordique et freestyle (mêmes fichiers FIS, quand ces disciplines entreront dans `sports.yaml`) ; biathlètes étrangers
- [x] Audit du site et parcours « favoris » (18/12/2026, demande du propriétaire) — défauts corrigés : noms des biathlètes
  inversés dans les résultats (« Simon Julia » : une biathlète suivie n'avait aucun résultat) et relayeurs en double ; équipes
  masculine et féminine mélangées ; équipe 1 et réserve mélangées ; forme présentée comme récente avec des données de septembre.
  Nouveau parcours : rangée de favoris cliquable et détail dans Résultats, résumés sur l'Accueil, « Tous » par compétition —
  156 tests, 134 contrôles navigateur
  - [x] hockey et Mondial de hand branchés le 18/12 (sites de la FFHG et de l'IHF) — 168 tests, 139 contrôles navigateur
  - [ ] reste (constats de l'audit) : ski alpin Coupe du monde, natation, Six Nations 2027, Pro D2 et Élite 1, calendrier F1 2027, résultats WRC 2026 ;
    5 matchs de Top 14 de septembre-octobre restés « à venir » chez ESPN (invisibles dans l'appli : ni à venir, ni résultat)
- [x] Étape 13 : ski et cyclisme séparés en 6 sports (19/12/2026) — résultats FIS (alpin, fond, saut, combiné), UCI route
  (Grands Tours, Monuments, Mondiaux) et VTT (XCO / XCC) ; athlètes du fond, du VTT, étrangers du biathlon et du nordique ;
  anciens réglages convertis sur le téléphone ; cache `jayclem-v9` — 184 tests, 167 contrôles navigateur
  - [x] vérification en ligne (19/12) : 55 contrôles réussis, 0 rejet ; liste FIS du ski alpin introuvable (fichier annoncé pas encore publié) → repli sur la liste précédente — 186 tests
  - [ ] reste : freestyle, snowboard, VTT descente ; Mondial de hand féminin et Mondial de hockey ; natation, rugby, F1 2027, WRC
- [~] Étape 14 : simplifier l'appli (21/12/2026, audit demandé par le propriétaire) — **vague 1 faite** : 6 familles de sports, amateurs
  éloignés cachés partout, matchs périmés écartés, « Programme TV à vérifier », cache `jayclem-v10` — 188 tests, 177 contrôles navigateur
  - audit du 21/12 : 15 sports, 3 288 événements, natation 0 événement, F1 2027 absente, Six Nations absent, foot sans Coupe d'Europe
  - [ ] reste : vague 2 (Ligue des champions, Coupe de France, Six Nations, Pro D2, natation, F1 2027, classements), vague 3 (« Ajouter à mon agenda », « Ce soir / ce week-end », premier lancement en une question)
  - **bloqués** : Mondiaux de hockey (iihf.com : vérification anti-robot) et Euros de hand (eurohandball.com : `/umbraco/` interdit par robots.txt) ; Mondial de hand féminin : attendre la publication par l'IHF
- [x] Étape 15 : foot et rugby limités à la première division (21/12/2026) — Ligue 1 + Ligue des champions, Ligue Europa, Coupe de France
  (clubs de Ligue 1 seulement) ; Top 14 + Champions Cup (clubs de Top 14 seulement) ; classement de la Ligue 1 ; Ligue 2, Arkema, Pro D2
  et Élite 1 retirées — 192 tests, 188 contrôles navigateur. Lecture réelle ESPN : 39 matchs de Ligue des champions, 36 de Ligue Europa,
  60 de Coupe de France, 57 de Champions Cup (avant la fenêtre de 6 mois), classement de 18 clubs
  - [x] vérification en ligne (23/12) : 0 rejet, compétitions retirées absentes ; 4 matchs de Coupe de France de clubs relégués (Metz, Nantes)
    affichés à tort → clubs de référence limités à la saison la plus récente — 193 tests
  - [x] classement du Top 14 : trouvé le 24/12 chez ESPN (étape 25)
- [x] Étape 16 : contenus 2027 (23/12/2026) — Six Nations 2027 (15 matchs), F1 2027 (24 Grands Prix), natation (Mondiaux 50 m et 25 m,
  Euros, JO) — 204 tests, 194 contrôles navigateur
  - vérification en ligne (23/12) : Six Nations et F1 bons ; natation vide à 10 h 24 UTC (World Aquatics : 401), puis **en ligne** à 11 h 23
    (48 épreuves, dont 45 courses) : refus passager. Dates de secours de Budapest 2027 et Los Angeles 2028 dans `calendriers/natation.yaml`
    (`seulement_si_absente: true` : ignorées dès qu'une source donne le championnat)
  - [ ] reste : résultats détaillés des Euros de natation (World Aquatics répond 404), Six Nations féminin 2027 (absent de TheSportsDB),
    résultats WRC
- [x] Étape 17 : recentrer sur les favoris (23/12/2026) — cœurs, Agenda et Résultats « Mes favoris / Tout », fenêtre « Filtrer », Accueil à deux
  rubriques, chaînes sur une ligne, cache `jayclem-v11` — 204 tests, 213 contrôles navigateur
  - [x] vérification en ligne (23/12) : 58 contrôles réussis, 0 rejet, cœurs et favoris bons
  - mesuré avec les vraies données (7 favoris, 11 sports) : Agenda de 8 écrans à 1,3 ; Accueil de 5,2 à 2,9
- [x] Étape 18 : un seul favori à la fois dans l'Agenda et les Résultats (23/12/2026) — cache `jayclem-v12`, 226 contrôles navigateur
- [x] Étape 19 : « Ajouter à mon agenda » (23/12/2026) — cache `jayclem-v13`, 212 tests, 235 contrôles navigateur
  - [x] essai du propriétaire sur iPhone (23/12) : page blanche → corrigé (cache `jayclem-v16`, 252 contrôles) ; [x] nouvel essai iPhone réussi ; [ ] reste : essai Android
- [x] Étape 20 : premier lancement en une question (23/12/2026) — recherche tolérante (`cherche` : sans tirets, mots dans le désordre), équipes de
  relais (« Norway ») retirées des athlètes, cache `jayclem-v14` — 213 tests, 241 contrôles navigateur
- [x] Étape 23 : « Suivre dans mon calendrier » (23/12/2026) — cache `jayclem-v17`, 216 tests, 262 contrôles navigateur ; 357 calendriers, 2 Mo
  - fausses données à date fixe : elles vieillissaient (un contrôle échouait selon le jour)
  - [x] abonnement aux Rapaces validé par le propriétaire sur son iPhone (24/12)
- [x] Étape 43 : handball des équipes de France (26/12/2026) — 357 tests, 415 contrôles, cache inchangé (`v29`)
  - ajoutés : qualifications de l'Euro masculin (`euro_hand_qualif`), amicaux hommes et femmes (`hand_amicaux`, `hand_amicaux_f`), Tournoi de France des 8 et 10/01/2027 saisi à la main
  - Mondial masculin 2027 : beIN Sports seul diffuseur au 26/12 ; aucune chaîne gratuite annoncée (à revoir les 9 et 13/01/2027)
  - [ ] à saisir quand la date est fixée : Pologne–France (10 ou 11/03), Roumanie–France (5 ou 6/05), match des Bleues à Paris le 10/04 (adversaire)
- [x] Étape 42 : fiches des compétitions finies et secours du Mondial de hand (26/12/2026) — 354 tests, 414 contrôles, cache `jayclem-v29`
  - la fiche d'une compétition s'ouvre sur la rubrique qui a quelque chose à montrer (`rubriqueUtile`, `fiches.js`) ; un bouton touché sur la fiche est respecté
  - Mondial de hand : numéros TheSportsDB 4895 (hommes) et 4896 (femmes), en secours du site de l'IHF ; un test refuse une compétition internationale sans numéro
- [x] Étape 41 : équipes de France oubliées (25/12/2026, signalé par le propriétaire : Euro féminin de hand absent) — 351 tests, 410 contrôles, cache inchangé (`v28`)
  - ajoutés : Euros de hand (femmes, hommes), Coupes du monde de foot (hommes, femmes), qualifications de l'Euro 2028, amicaux des Bleues, Championnat des Nations et test-matchs de rugby, WXV féminin, Mondial de hockey Division 1, podiums moto de l'automne 2026 ; Six Nations féminin rebranché (identifiant 5563), ses 5 matchs de 2027 saisis à la main sans heure
  - revue de tous les sports le 25/12 : ski, biathlon, cyclocross, VTT, natation (petit bassin), F1, championnats français complets
  - [ ] manques connus, sans source gratuite fiable : podiums WRC et motocross, Euro de natation d'août 2026
  - [ ] hockey : dates de la Division 1 (1er au 7 mai 2027) provisoires chez la source, matchs masqués d'ici là ; Mondial féminin élite à Québec en novembre 2027, à ajouter
- [x] Étape 40 : Sprint du samedi en MotoGP (25/12/2026) : 22 lignes « Grand Prix … · Sprint » avec leur heure, podiums compris ; nationalité des pilotes corrigée ; courses passées retrouvées jour par jour — 338 tests, 410 contrôles, cache inchangé (`v28`)
  - [ ] à contrôler en ligne : podiums 2027 après le premier week-end (6 et 7/03)
- [x] Étape 39 : heures de départ de la moto (25/12/2026) : 22 Grands Prix MotoGP, 14 en Moto2 et Moto3, à l'heure française ; dates du Portugal, de Malaisie, d'Indonésie et de Valence confirmées — 326 tests, 410 contrôles, cache inchangé (`v28`)
  - [ ] heures Moto2 et Moto3 à compléter dans `moto.yaml` pour les 8 exceptions (Qatar, Austin, Assen, Sachsenring, Brno, Misano, Motegi, Adélaïde), dès que MotoGP les publie
- [x] Étape 38 : heures de départ du cyclocross (25/12/2026, signalé par le propriétaire) : une ligne élites femmes et une ligne élites hommes par manche, à leur heure ; France et Mondiaux aussi ; chaînes du championnat de France — 309 tests, 410 contrôles, cache inchangé (`v28`) — en ligne et vérifié le 25/12
  - [ ] à contrôler en ligne le jour d'une manche : « à venir » puis « en cours », aucune ligne double ni perdue
  - [ ] encore sans heure (relevé du 25/12) : VTT, cyclisme sur route, motocross, Mondiaux nordiques, une partie du saut et du combiné (pas encore publiées par la FIS) ; rallyes sur 4 jours
- [x] Étape 37 : rallye et moto soignés (25/12/2026) : `calendriers/rallye.yaml` (15 rallyes, 4 jours, ville de base : Monte-Carlo à Gap), noms français et villes posés sur les courses de TheSportsDB (`Calendrier.habiller`, champ `alias`), séances et spéciales écartées — 300 tests, 410 contrôles, cache inchangé (`v28`)
  - [x] en ligne le 25/12 : 15 rallyes, 0 rejet
  - [ ] « en cours » du 21 au 24/01 pour le Monte-Carlo
  - [ ] pas de podium de rallye : ni TheSportsDB (réponse vide) ni ESPN (pas de WRC) ; piste à étudier avec l'accord du propriétaire : Wikipédia (réseau à ouvrir), aussi pour les classements MotoGP et WRC
- [x] Étape 36 : motocross 2027 complété (25/12/2026) : 3 Grands Prix manquaient (Montevarchi, Riola Sardo, Ziyang), circuits d'Almonte et de Payerne ajoutés ; 20 Grands Prix. Trouvé par le premier entretien mensuel. Cache inchangé (`v28`)
- [x] Étape 35 : bouton « Ajouter à mon programme » et appli qui dure (24/12/2026, demandes du propriétaire) — cache `jayclem-v28`, 287 tests, 410 contrôles navigateur
  - bouton sous le match (il était sous la date, « À voir ») ; il devient « Dans mon programme »
  - audit « dans un an » : robot lancé sur les vraies sources à d'autres dates (déc. 2025, juil. et déc. 2027) : ski, biathlon, foot, rugby, hockey, natation trouvent la bonne saison
  - cyclisme sur route : dates à venir lues sur le calendrier de l'UCI (`_route_a_venir()`), classe lue sur la page de détail (élites seulement) ; 16 courses 2027 dont 7 féminines (0 avant) ; Vuelta corrigée : 4 septembre
  - Mondial de hand : édition trouvée toute seule (`_editions()`), hommes et femmes ; Starligue et Ligue féminine trouvées sans le nom du sponsor
  - appli ouverte le 24/12/2027 dans les contrôles, robot arrêté ou en marche : aucune erreur, favoris gardés
- [x] Étape 34 : chaînes TV vérifiées (24/12/2026, demande du propriétaire) — cache `jayclem-v27`, 284 tests, 393 contrôles navigateur
  - 976 rendez-vous à venir sur 1 078 ont des chaînes confirmées (0 avant). Fausses chaînes retirées : TF1 (Mondial de hand), L'Équipe (ski alpin, motocross),
    beIN Sports (Ligue 1, Ligue des champions), France TV (Giro, Vuelta), Sport en France (hand féminin ; hockey : le vendredi seulement)
  - sources : recherches web du 24/12 (annonces des ligues et diffuseurs), page de l'UCI lue directement ; les autres pages n'étaient pas accessibles d'ici
  - chaînes toujours recalculées par `build.py` (`chaines_evenement()`), même pour un événement repris de la collecte précédente
  - dates corrigées : Tour de France dès le 02/07/2027, Mondiaux de cyclisme sur route du 29/08 au 05/09 (et non fin septembre)
  - [ ] à revoir début janvier : une chaîne gratuite pour les Bleus au Mondial de hand (13/01) ? Droits des Mondiaux de ski (février) ?
- [x] Étape 33 : heures du saut à ski et du combiné nordique (24/12/2026) — 278 tests, 392 contrôles navigateur ; robot seulement, `sw.js` inchangé
  - la page de la FIS donne l'heure trop tard ; `fis_programme.py` la lit dans le PDF « Event Program » de l'étape (60 jours à l'avance, 25 PDF au plus par collecte).
    Heure de la page toujours prioritaire ; doute, fuseau inconnu ou programme vide (Lake Placid) : pas d'heure, jamais devinée
  - fiabilité : 38 courses passées sur 38 identiques à la page officielle. Combiné : heure du premier départ (saut ou ski)
  - **dépendance `pypdf`** (accord du propriétaire, 24/12), version 7.4.2 : la 6.17.0 avait des failles connues (pip-audit)
  - [x] contrôlée en ligne (24/12, 19 h 02) : les 8 heures de la Tournée des 4 Tremplins, et toutes les courses de janvier
- [x] Étape 32 : courses par équipes du ski (24/12/2026) — 261 tests, 392 contrôles navigateur ; robot seulement, `sw.js` inchangé
  - cause : la FIS écrit une ligne par nation (`table-row_theme_main`) puis une par équipier (`…_additional`) ; `lignes_resultats()` ne lisait que les lignes simples.
    5 courses sans classement, une vingtaine à venir (relais, saut par équipes, combinés, Mondiaux)
  - noms des nations en français, numéro gardé (« Suède 1 », `nom_equipe_nationale()`, `pays.py`), relais du biathlon compris ; `est_nation()` : jamais prises pour des athlètes
  - comparé aux vraies pages : 10 courses par équipes, 19 individuelles inchangées. Les équipiers ne sont pas gardés (choix : ne pas alourdir)
  - [x] contrôlée en ligne (24/12, 18 h 40) : 5 courses par équipes et 4 relais exacts, aucune course terminée sans classement, 61 contrôles
- [x] Étape 31 : « Mon programme » (24/12/2026, demande du propriétaire) — cache `jayclem-v26`, 259 tests, 392 contrôles navigateur ; `vues/programme.js`
  - 4e onglet (Agenda, **Programme**, Résultats, Mes favoris) ; bouton **« À voir »** (`boutonVoir()`) sous la date, à la place de « Ajouter » : Agenda, fiches, fiche d'une course
  - dans Programme : « Mon calendrier » (`lienAgenda()`, même solution iPhone), « Retirer », puis « Déjà passés » avec le résultat pendant 7 jours
  - `prefs.programme` : 100 au plus, `{id, sport, date, fin, nom}` contrôlés champ par champ ; ses sports sont chargés par `chargerUtiles()`
  - `retrouver()` : par identifiant, sinon même nom aux mêmes dates (« Manche 5 – Koksijde » → un résultat par catégorie) ; `actualiser()` suit les dates déplacées
  - plus publié par la source : la ligne reste, avec une mention ; jamais effacée en silence avant sa date
  - [x] contrôlée en ligne (24/12, 15 h 48, avec l'étape 30) : 29 fichiers identiques au dépôt, parcours « À voir » simulé sur iPhone, Android, 320 px et ordinateur, 61 contrôles, 415 courses, 0 rejet, robot 27 min
  - [x] « À voir » puis « Mon calendrier » validés par le propriétaire sur son iPhone (24/12)
- [x] Étape 30 : lignes plus claires (24/12/2026, demande du propriétaire) — cache `jayclem-v25`, 259 tests, 365 contrôles navigateur
  - **mois toujours écrit** (`jourEtMois()`, `outils.js`), sur une 2e ligne dans les cases ; année ajoutée au-delà de 300 jours. Avant : caché à moins de 20 jours
  - **nom du sport** (`nomDuSport()`, `.nom-sport`, couleur `--sport`, une seule pour tous les sports) sous les équipes, la course et sur les cartes ; pas dans une fiche
  - nom du sport aussi sous chaque favori de la rangée du haut (`.puce-nom-sport`, avec l'étape 31) : « France féminine » se distingue entre ski et foot
  - dessins retouchés à la demande du propriétaire : joueur qui frappe (foot), guidon droit et pneus à crampons (VTT), ski ajouté (biathlon)
  - **15 dessins pleins** (`SPORTS` dans `icones.js`, 96 × 96), de Phosphor (MIT), Material Symbols (Apache 2.0) ou dessinés ici : `app/icones/LICENCES.txt`. Tracés copiés, aucune dépendance
  - « Idées à ajouter » : seulement quand on n'a encore aucun favori
- [x] Étape 29 : logo « Élan », couleurs « Nuit et citron » (24/12/2026) — cache `jayclem-v24`, 259 tests, 348 contrôles navigateur
  - le logo remplace le carré « JC » et la ligne « JayClem Sports » en haut de l'écran ; anciens fichiers `icone-*.png` supprimés
  - iPhone : l'icône est figée à l'installation → supprimer puis réinstaller l'appli (les favoris du téléphone sont alors perdus)
  - [x] contrôlée en ligne (24/12, 12 h 15, avec l'étape 28) : icônes et fichiers identiques au dépôt, premier lancement iPhone et Android simulés, favoris gardés, 61 contrôles, 415 courses, 0 rejet, robot 27 min
- [x] Étape 28 : partage avec les amis (24/12/2026) — cache `jayclem-v23`, 259 tests, 334 contrôles navigateur ; `vues/partage.js`
  - « Mes favoris » : « Installer l'appli » (iPhone : étapes Safari, en tête au premier lancement ; Android et ordinateur : bouton dès que Chrome envoie
    `beforeinstallprompt`, sinon le menu ⋮ ; caché si déjà installée), « Partager l'appli », « À propos ». Balises `og:` dans `index.html`
  - iPhone : les favoris choisis dans Safari **ne suivent pas** dans l'appli installée (mémoires séparées)
  - [ ] reste : essai sur un vrai Android
  - [x] `main` verrouillée par le propriétaire (24/12), réglages vérifiés : règle « Protéger main » active, sans exception
- [x] Étape 27 : courses manquantes (24/12/2026) — cache `jayclem-v22`, 259 tests, 324 contrôles navigateur
  - défaut ancien : la clé anti-doublon « même nom, même année » supprimait les courses d'une même source (ski alpin : 16 publiées sur 85, biathlon 24 sur 58, VTT 9 sur 48).
    Elle ne sert plus qu'entre **deux sources différentes** (`cle_annuelle()` dans `build.py`) ; une source n'est dédoublonnée que par identifiant ou « même jour, même nom »
  - FIS : jour publié avant l'heure (`data-date` sans `data-iso-date`) → course sans heure ; heure avant 6 h → faute de frappe, ignorée ; Tour de Ski = catégorie `SWC` ;
    lieux de nation `FIS` (total du Tour de Ski, des Quatre Tremplins) et « Overall » ignorés ; annulée = `status__item_cancelled`
  - MotoGP : les « Sprint Race » de TheSportsDB sont écartées (celle d'Italie prenait la place du Grand Prix)
  - **leçon : vérifier aussi ce qui manque**, pas seulement que ce qui est affiché est juste. Le journal du robot écrit le nombre d'événements écartés par source
  - vérifié course par course sur les vrais sites (FIS, IBU, UCI) : 0 absente, 0 en double ; autres sports : seuls les matchs d'avant les 6 mois manquent, sauf 5 matchs du Top 14 dont ESPN n'a jamais donné le score
  - [x] recompté en ligne (24/12, 11 h 50) : 415 courses attendues (ski, biathlon, VTT), 415 publiées, 0 en double ; 1 643 fichiers d'agenda, 353 calendriers justes, 0 rejet
  - [ ] reste : 5 courses par équipes (fond, saut, combiné) terminées sans classement affiché
- [x] Étape 26 : « Mes favoris » simplifié (24/12/2026) — sans choix des sports, premier écran fusionné ; cache `jayclem-v20`, 232 tests, 306 contrôles navigateur
  - perdu volontairement : les boutons « Français » et « Juniors » de l'ancien choix d'athlète ; on tape « ski alpin france » ou « junior » avec le nom
- [x] Étape 25 : classements (24/12/2026) — 1re proposition : affichage, sports d'équipe et bouton « + » en haut ; cache `jayclem-v19`, 232 tests, 303 contrôles navigateur
  - vérifié sur les vraies données du 24/12 : noms identiques aux matchs dans les 13 classements lus ; nombre de victoires recompté avec nos résultats
  - [x] 2e proposition : biathlon, ski alpin, fond, saut, combiné, cyclocross ; cache `jayclem-v21`, 252 tests, 321 contrôles navigateur ; vérifié sur les vraies sources du 24/12 (12 tableaux lus)
  - [x] contrôle en ligne de la v21 (24/12, 10 h 40 ; v20 publiée avec elle) : 26 classements, 12 tableaux individuels identiques aux sites officiels, favoris gardés, premier lancement, 353 calendriers justes, 0 rejet, robot 27 min
- [x] Étape 24 : 3 onglets, sans ville, une seule présentation (24/12/2026, demande du propriétaire : « on s'y perd ») — cache `jayclem-v18`,
  216 tests, 284 contrôles navigateur
  - bandeau du haut refait dans la même proposition (n°31) : une seule rangée et « + »
  - [x] contrôlée en ligne le 24/12 : 61 contrôles, 353 calendriers justes, anciens réglages convertis, aucune erreur
  - l'ancienne adresse `#accueil` ouvre l'Agenda (`manifest.json` garde `start_url: ./#accueil` : ne pas changer, les applis installées s'en servent)
  - la publication `villes.json` et `cities.yaml` restent : le robot s'en sert pour rattacher les clubs à leur ville (« à Rouen », recherche « Gap »)
- [x] Étape 22 : retours du propriétaire sur son iPhone (23/12/2026) — cache `jayclem-v16`, 213 tests, 252 contrôles navigateur
  - [x] « Ajouter » ouvrait une page blanche dans l'appli installée → `agendaIphone()` (Safari ou partage)
  - [x] « les nouveaux favoris n'apparaissent pas » : la vue « Tous » s'arrêtait au premier mois et l'accueil à 8 cartes. Règle : **un favori n'est
        jamais absent**. Au moins 10 lignes, puis `autresFavoris()` (`filtres.js`) montre le prochain rendez-vous (ou le dernier résultat) des autres,
        ou les nomme si rien n'est publié ; ajouter un favori ramène à « Tous » (`oublierChoix()`) ; accueil : 20 cartes
  - [x] « Ajouter » validé par le propriétaire sur son iPhone (23/12)
- [x] Étape 21 : audit avant partage aux amis (23/12/2026, `SECURITE.md`) : 0 critique, 0 élevée — cache `jayclem-v15`, 213 tests, 244 contrôles navigateur
  - **données fraîches dès l'ouverture** (`sw.js` : réseau d'abord, copie du téléphone sans réseau ou après 2,5 s) ; nouvelle version appliquée à
    l'ouverture ; relecture après 30 min en arrière-plan. Avant : l'appli montrait les données de l'ouverture précédente
  - clarté : « Mettre en favori » (au lieu de « Ajouter », confondu avec l'agenda), « Partager cette fiche », pays en toutes lettres, fiches
    compétition par 20 lignes (Ligue 1 : 19 écrans → 7), « Ce soir » seulement à partir de 18 h, mode d'emploi dans `GUIDE.md`
  - [x] 16 branches fusionnées supprimées par le propriétaire (23/12)
  - [ ] reste (propriétaire) : support GitHub (SECURITE.md, point 1) ; `main` verrouillée le 24/12
  - [x] chaînes TV vérifiées à l'étape 34
- [x] Filet de sécurité renforcé (23/12/2026) : hockey et natation, voir « collecte précédente » — 207 tests
- [ ] **Données réelles maigres avec la clé gratuite TheSportsDB** (ex. 34 matchs de foot au 17/12, presque tous passés)
  - [x] choix du propriétaire (17/12) : **football-data.org gratuit** pour la Ligue 1 — lecteur « complet », 102 tests
  - [x] clé ajoutée en secret GitHub `FOOTBALL_DATA_KEY` le 17/12 : Ligue 1 complète en ligne (306 matchs)
  - [x] plan B (17/12) : **ESPN** en secours gratuit (foot, rugby) — 114 tests
  - [x] API-Sports gratuit essayé : saison en cours refusée → abandonné
  - [x] **choix du propriétaire (17/12) : rester gratuit.** Hand et hockey viennent de TheSportsDB (clé publique), gardés par le
    filet « collecte précédente ». 1re collecte avec ESPN : 1 224 événements (foot 758, rugby 258, Magnus 17, Starligue 17).
    Option écartée pour l'instant : clé TheSportsDB personnelle (environ 9 $/mois, une seule clé pour tous les sports)
