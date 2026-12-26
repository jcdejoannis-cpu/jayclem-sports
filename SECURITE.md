# JayClem Sports — rapport de sécurité

**Date :** 23/12/2026, audit complet avant de partager l'appli aux amis (étape 21).
**Adresse vérifiée :** https://jcdejoannis-cpu.github.io/jayclem-sports/
**Précédents rapports :** 17/12/2026 (première mise en ligne), 18/12/2026 (étape 11).

Gravités : **critique** (à corriger tout de suite), **élevée**, **moyenne**, **faible**, **info** (rien à corriger).

## Résumé
| Gravité | Nombre | Détail |
|---|---|---|
| Critique | 0 | |
| Élevée | 0 | |
| Moyenne | 1 | ancien e-mail encore visible dans d'anciennes copies chez GitHub (point 1, action du propriétaire) |
| Faible | 1 ouverte | pas d'en-têtes HTTP sur GitHub Pages (point 4, accepté) |
| Info | le reste | rien à corriger |

## 1. Données sensibles et risques propres à l'appli
| Donnée | Où elle est | Risque principal | Protection | Vérifié |
|---|---|---|---|---|
| Clé football-data | secret GitHub `FOOTBALL_DATA_KEY` | fuite dans le code, les journaux ou les fichiers publiés | jamais dans le code ; journaux sans adresse complète ; le robot bloque la publication si la clé apparaît dans `app/` | gitleaks, recherche dans les données en ligne |
| Position GPS | **plus jamais demandée** (24/12) | — | fonction supprimée ; ville et rayon enregistrés avant sont effacés à l'ouverture | test : aucun appel, même si le navigateur l'autorise |
| Préférences (sports, favoris, thème) | téléphone (localStorage) | valeurs piégées, envoi à un serveur | chaque valeur relue est contrôlée ; aucune n'est envoyée | tests de pièges + test « aucune préférence dans une adresse » |
| Saisies (recherche d'équipe, d'athlète…) | téléphone | injection de code, envoi | 40 caractères au plus, comparées aux listes connues, jamais envoyées | tests |
| E-mail du propriétaire | historique git | lecture publique | historique réécrit le 18/12 (voir point 1) | `git log` : aucune adresse personnelle |
| Données des sites tiers (ESPN, FFHB…) | collecte | texte ou lien piégé | `validate.py` refuse `<`, `>`, caractères de contrôle, liens non https ; listes fermées | pièges dans les tests |
| Noms de personnes privées (arbitres sur le site FFHB) | pages de la FFHB | publication de données personnelles | jamais lus ni gardés | recherche dans les données en ligne : aucun |
| **Noms d'athlètes, dont des juniors mineurs** (ajout du 18/12, étape 12) | listes officielles FIS, IBU, UCI, World Aquatics → `data/athletes/*.json` (public) | publier plus que nécessaire sur des personnes réelles, en particulier des mineurs | seulement nom, nation, genre, catégorie, niveau, disciplines (`validate.athlete()`, liste fermée) ; **jamais** de date ou d'année de naissance, de club, de photo ni de numéro de licence ; personne de moins de 16 ans ; sources officielles et publiques | tests « aucune date, club ni numéro » sur les fichiers produits ; à refaire sur les fichiers en ligne |

**« Chaque utilisateur n'accède qu'à ses propres données ».** L'appli n'a **ni compte ni serveur** : les données de chacun restent
sur son téléphone, et personne d'autre ne peut les lire. Ce contrôle est donc testé autrement : sur tout un parcours de l'appli,
**toutes** les requêtes sont des lectures (GET) des fichiers de l'appli, sur le même site, sans aucune préférence ni saisie dans
l'adresse (`outils/verifier_appli.js`, partie 6 quater). Si des comptes arrivent un jour, il faudra un contrôle côté serveur, ligne
par ligne (voir CLAUDE.md).

## 2. Points relevés

### Moyenne
1. **Ancien e-mail du propriétaire dans d'anciennes copies chez GitHub.**
   - **Avant :** l'adresse personnelle était dans 3 commits publics (« Initial commit », fusions n°1 et n°2).
   - **Fait le 18/12 (avec l'accord du propriétaire) :** historique réécrit (push forcé) ; ces 3 commits portent maintenant
     l'adresse masquée de GitHub. Contenu des fichiers identique (vérifié). Les fusions suivantes utilisaient déjà l'adresse masquée.
   - **Reste, à faire par le propriétaire :**
     - supprimer les 10 anciennes branches `claude/…` déjà fusionnées (elles contiennent l'ancien historique) : sur GitHub,
       **Code → Branches**, puis la corbeille sur chaque branche `claude/…` sauf celle de l'audit, encore ouverte ;
     - GitHub garde aussi une copie des anciennes demandes de fusion n°1 et n°2. On ne peut pas l'effacer soi-même : il faut
       demander au support GitHub (https://support.github.com, « Remove sensitive data / cached views »). Ces copies ne se trouvent
       qu'avec leur adresse exacte.
   - **Pour l'avenir :** garder cochés **Settings → Emails → Keep my email addresses private** et
     **Block command line pushes that expose my email**.

### Faible
2. **Clé inutile donnée au robot — corrigé.** Le secret `APISPORTS_KEY` (API-Sports, abandonné) était encore transmis au robot.
   Le propriétaire l'a supprimé de GitHub le 18/12, et le robot ne le demande plus (moindre droit). Le code mort « apisports »
   est retiré.
3. **Adresse mal formée qui bloquait l'appli — corrigé.** Un lien partagé comme `…/#%E0%A4%A` faisait planter l'affichage
   (`decodeURIComponent`). Il ramène maintenant à l'Accueil (testé).
4. **Pas d'en-têtes de sécurité HTTP sur GitHub Pages.** GitHub Pages ne permet pas de les choisir. La politique de sécurité du
   contenu est dans la page (`default-src 'self'`, `object-src 'none'`, `base-uri 'none'`, `form-action 'none'`, pas de
   « referrer »). Un autre site pourrait afficher l'appli dans un cadre, mais elle n'a ni compte, ni paiement, ni action sensible.

### Info
5. **Sources non officielles.** ESPN (API non officielle) et la FFHB (pages web, pas une API) peuvent changer sans prévenir.
   Leurs données passent par la même validation ; en panne, la collecte précédente prend le relais. Pour la FFHB, seuls les blocs
   de données des pages sont lus (`json.loads`, ou `ast.literal_eval` qui ne lit que des valeurs et n'exécute jamais de code),
   avec une taille maximale par page (3 Mo).
6. **Liens des clubs** (`clubs.yaml`) : vérifiés à la main, https seulement, chaque réseau social vers son propre site (testé).
   L'appli les ouvre dans un nouvel onglet (`noopener noreferrer`) et ne charge jamais de page de réseau social (testé).
7. **Dépôt public** (choix du propriétaire, pour GitHub Pages gratuit) : aucun secret (gitleaks, tout l'historique), aucune donnée
   d'utilisateur.
8. **Robot GitHub (Actions)** : lecture seule par défaut, droit de publier seulement à l'étape de publication ; actions épinglées
   sur un SHA ; dépendances figées avec empreintes et suivies par Dependabot ; clés seulement aux étapes qui en ont besoin ;
   aucune donnée venant d'un événement GitHub n'est insérée dans une commande.
9. **Collecte** : `yaml.safe_load` partout ; aucun `eval`, `exec`, `pickle`, `subprocess` ; adresses construites seulement depuis la
   configuration ; les noms de fichiers viennent du registre `sports.yaml`, jamais des sources externes ; délai entre requêtes,
   User-Agent générique, `robots.txt` respecté.
10. **Listes d'athlètes (18/12)** : le zip FIS est lu en mémoire (téléchargement limité à 15 Mo, seuls deux fichiers ouverts après
    contrôle du nom et de la taille décompressée : pas de « bombe zip ») ; l'API de résultats de l'IBU exige une authentification et
    n'est pas contournée (on lit la liste publique du site officiel) ; ProCyclingStats écarté (ses conditions interdisent les robots) ;
    World Aquatics limite le rythme : 4 s entre deux requêtes. Une liste publiée la fois précédente est revalidée avant d'être reprise.
11. **Cyclocross (18/12)** : sources officielles de l'UCI, publiques et sans clé (robots.txt de uci.org : tout autorisé). La date
    de naissance, l'âge, le dossard et l'équipe donnés par DataRide sont jetés dès la lecture (testé : absents des fichiers publiés) ;
    80 courses au plus par collecte ; le classement gardé est plafonné à 30 lignes par la validation ; un nom piégé fait rejeter la course.
12. **Parcours favoris (18/12)** : la nouvelle adresse `#favori-<id>` passe par le même filtre que les fiches (lettres, chiffres,
    `:_.-`, 80 caractères) ; un favori inconnu est ignoré. La conversion des anciens suivis féminins (`-f`) n'accepte que des
    identifiants valides présents dans la liste publiée, puis réenregistre les préférences (toujours sur le téléphone seulement).
13. **Hockey et Mondial de hand (18/12)** : sites officiels, publics et sans clé. FFHG (`www.hockeyfrance.com`, adresse
    JSON de ses pages « Calendrier / Résultats » ; robots.txt : tout autorisé sauf les statistiques individuelles, non lues) ;
    IHF (`www.ihf.info`, pages HTML des jours de match ; robots.txt : `/competitions` autorisé). Seuls les noms d'équipes, dates,
    scores, salles et points sont gardés (ni logo, ni joueur, ni identifiant interne) ; pages IHF limitées à 1 Mo, 30 jours au
    plus ; texte des pages débarrassé des balises puis revalidé (un `&lt;script&gt;` caché devient `<script>` et le match est
    rejeté) ; adresse IHF et fuseau horaire de `config.yaml` contrôlés. Une requête par seconde.
14. **Ski et cyclisme en 6 sports (19/12, étape 13)** : sites officiels, publics et sans clé. FIS (`www.fis-ski.com/DB`,
    robots.txt : `/DB` autorisé) : pages calendrier, étape et résultats, 2 Mo au plus par page, 60 étapes et 120 pages de
    résultats au plus par collecte ; seuls le rang, le nom, la nation et le temps (ou les points) sont lus, et seulement dans
    le tableau des résultats (ni jury, ni code FIS, ni année de naissance, ni marque de skis). UCI DataRide pour la route et le
    VTT (mêmes protections que le cyclocross ; descente, enduro et marathon ignorés). Courses finies reprises de la
    publication précédente au lieu d'être relues (moins de requêtes) et **revalidées**. Liste FIS du ski de fond : même lecteur
    de zip que l'alpin (taille limitée). Athlètes étrangers du biathlon et du nordique tirés des 30 premiers des résultats,
    passés par `validate.athlete()` (champs fermés, jamais de date de naissance). Dans l'appli, les anciens réglages
    (« ski », « cyclisme », `edf-ski-f`, `ski:<athlète>`) sont convertis une fois sur le téléphone : seules ces formes
    exactes sont touchées, le résultat repasse par le contrôle des identifiants.
15. **Familles de sports (étape 14, 21/12/2026)** : la liste des familles est fermée (`collector/sports.yaml`) ; le collecteur refuse
    un sport sans famille connue, et l'appli ignore toute famille mal formée ou inconnue (`donnees.js`, `filtres.js`). Aucun
    nouveau réseau, aucune nouvelle donnée, texte en `textContent`. Les matchs « à venir » périmés sont écartés avant publication.
16. **Première division seulement (étape 15, 21/12/2026)** : aucune nouvelle source (ESPN, déjà autorisée) ; les noms de clubs de référence
    ne servent qu'à **supprimer** des matchs ; le classement de la Ligue 1 passe par `validate.classement()` et n'est publié que s'il date
    de la saison en cours. Les suivis d'équipes disparues (Ligue 2, Pro D2) sont ignorés par l'appli sans erreur (testé).
17. **Contenus 2027 (étape 16, 23/12/2026)** : aucun nouveau site ni clé (TheSportsDB, ESPN et World Aquatics déjà autorisés) ; identifiants de
    World Aquatics vérifiés (nombre ou UUID) avant d'entrer dans une adresse ; pages et requêtes plafonnées ; seuls rang, nom, nation et temps
    gardés (ni âge, ni photo, ni identifiant) ; piège « <SCRIPT> » testé et rejeté.
18. **Appli** : aucun `innerHTML`, `eval`, `new Function`, `document.write` ; tout texte par `textContent` ; identifiants des
    adresses filtrés (lettres, chiffres, `:_.-`) ; le service worker ne met en cache que le même site ; aucune bibliothèque
    JavaScript extérieure (donc rien à auditer avec `npm audit`).
19. **Recentrage sur les favoris (23/12)** : changement d'affichage seulement. Les cœurs n'acceptent que des identifiants au format contrôlé
    (`idValide`, 200 au plus) ; anciens liens `#favori-<id>` : même filtre que les fiches ; aucun favori ne quitte le téléphone (testé).
    Les réglages de l'ancien accueil (`ordre`, `masques`) sont ignorés à la lecture.
20. **Reprise des données publiées (23/12)** : le robot relit aussi les classements de notre propre site ; taille limitée, revalidés comme toute
    donnée externe, repris seulement si leur source est en panne. Un refus (401, 403) n'est jamais contourné.
21. **Un seul favori à la fois (23/12)** : affichage seulement ; le choix doit figurer dans les favoris contrôlés, il reste en mémoire et n'est pas envoyé.
22. **« Ajouter à mon agenda » (23/12)** : l'appli ne lit ni n'écrit le calendrier du téléphone, elle propose un fichier `.ics` public de ce site.
    Textes validés, puis échappés (norme RFC 5545, testé avec un nom piégé) ; nom de fichier limité à `a-z 0-9 _ -` ; aucune donnée personnelle dedans.
23. **Premier lancement en une question (23/12)** : saisie limitée à 40 caractères, comparée aux listes connues sur le téléphone, jamais envoyée ;
    essai avec une saisie piégée sans effet. Les choix passent par les mêmes contrôles que les autres favoris.
24. **Branche `main` — verrouillée le 24/12 par le propriétaire.** Règle « Protéger main » vérifiée : active, sur la branche par défaut, sans
    exception ; suppression et push forcé bloqués, proposition obligatoire (0 approbation). Pour la refaire : **Settings → Rules → Rulesets → New branch ruleset**, cible « Default branch », cocher « Restrict deletions »,
    « Require a pull request before merging » (0 approbation) et « Block force pushes ». Pas à pas : `GUIDE.md`, section 2 ter.
25. **Fraîcheur des données (23/12) — corrigé.** L'appli montrait à l'ouverture les données de l'ouverture précédente (pas une faille, mais une
    information fausse). Les données en ligne passent maintenant d'abord ; la copie du téléphone sert sans réseau, ou après 2,5 s d'attente.
26. **« Partager cette fiche » (23/12)** : la fenêtre de partage du téléphone reçoit seulement le titre et l'adresse de la fiche (testé), jamais
    les favoris ni la ville.
27. **Agenda sur iPhone (23/12)** : l'appli installée confie à Safari l'adresse d'un fichier de ce site (jamais une adresse venue des données), ou
    le fichier lui-même à la fenêtre de partage. Aucune donnée personnelle dedans.
28. **Anciennes branches** : les 16 branches fusionnées ont été supprimées par le propriétaire le 23/12 (reste du point 1 : le support GitHub).
29. **« Suivre dans mon calendrier » (23/12)** : calendriers publics, les mêmes pour tous, avec seulement des matchs ; l'appli n'enregistre ni n'envoie
    qui suit quoi. **À savoir :** le fournisseur du calendrier (Apple, Google…) connaît l'équipe suivie, comme pour tout abonnement. L'identifiant de l'équipe
    est contrôlé (`idValide`) et l'adresse mène toujours à ce site. Textes échappés : aucun nom ne peut ajouter une ligne.
30. **Moins de données personnelles (24/12)** : l'appli n'a plus ni position, ni ville, ni rayon. Les valeurs déjà enregistrées sont effacées du
    téléphone à la première ouverture (testé). GitHub Pages ne permet pas d'envoyer un en-tête `Permissions-Policy` : la protection vient de l'absence
    totale d'appel à la position dans le code, contrôlée à chaque vérification. Nouveau lien « Actus » de la recherche : adresses vérifiées de `clubs.yaml`, en https.
31. **Classements (24/12)** : aucun nouveau site ni clé. Contrôlés par le robot (`validate.classement` : 12 tableaux et 60 lignes au plus, textes et nombres
    bornés, HTML refusé), puis par l'appli (`chargerClassement`), et écrits en texte seul. Un classement incomplet est refusé en entier ; une panne garde le dernier
    publié, daté, 3 semaines au plus. Les favoris ne quittent pas le téléphone : le fichier lu est le même pour tous.
32. **Mes favoris simplifié (24/12)** : le téléphone ne garde plus que les favoris et le thème ; l'ancien choix des sports est effacé à l'ouverture (testé).
    Recherche unique : 40 caractères au plus, comparée sur le téléphone aux listes publiques, jamais envoyée (testé avec une saisie piégée).
33. **Classements individuels (24/12)** : mêmes sites que les résultats (IBU, FIS, UCI), aucune clé. Ces sites donnent aussi date de naissance, âge et numéro
    de licence : seuls la place, le nom, le pays et les points sont publiés (vérifié par un test). Page qui change, nom piégé ou ligne illisible : refusés (testé).
34. **Courses manquantes (24/12)** : défaut de justesse, pas de fuite de données. Dates de la FIS lues par format strict (date piégée ou impossible : course écartée, testé).
35. **Partage avec les amis (24/12)** : « Envoyer à un ami » ne transmet que le nom et l'adresse de l'appli, jamais les favoris (testé). Aperçu du lien : texte et icône de ce
    site, aucun suivi. Aucun compte, aucune donnée reçue : un ami de plus n'ajoute aucune donnée personnelle à protéger.
36. **Dessins des sports (24/12)** : tracés copiés dans l'appli (formes seulement, aucun code, aucun lien extérieur, aucune dépendance), contrôlés un par un ; licences dans `app/icones/LICENCES.txt`.
37. **« Mon programme » (24/12)** : le téléphone garde en plus la liste choisie (identifiant, sport, dates, nom de l'événement ; 100 au plus). Aucun envoi, jamais dans un lien
    partagé. Relue champ par champ : identifiant, sport, date, nom piégés ou trop longs écartés (testé). « Effacer mes choix » l'efface aussi (testé).
38. **Courses par équipes (24/12)** : mêmes pages de la FIS, aucune clé. Seuls la nation, la place et le temps sont gardés : ni équipier, ni année de naissance, ni code FIS
    (testé). Nom piégé refusé par la validation (testé).
39. **Programmes PDF de la FIS (24/12)** : ils contiennent les téléphones et e-mails des organisateurs ; seules les heures en sortent, rien d'autre n'est gardé ni journalisé (testé).
    PDF piégé : adresse limitée à `assets.fis-ski.com` en HTTPS, taille, pages, mémoire et durée bornées, lecture dans un programme à part qui ne reçoit
    aucune clé du robot (testé). Dépendance `pypdf` 7.4.2 figée avec empreinte ; la version 6.17.0, avec des failles connues, a été écartée grâce à `pip-audit`.
40. **Chaînes TV (24/12)** : tableau relu à la main, aucune nouvelle source ni clé. Les liens restent limités aux sites de ce tableau, en HTTPS (testé).
41. **Calendrier route de l'UCI (24/12)** : même site officiel, sans clé. Les pages de détail ne sont lues que sur `www.uci.org`, à une adresse de forme fixe,
    taille et nombre limités ; un lien vers un autre site est refusé (testé). Édition du Mondial de hand : même règle sur `www.ihf.info`.
42. **Heures du cyclocross (25/12)** : même site officiel de l'UCI, sans clé. La page est cherchée à une adresse de forme fixe sur `www.uci.org`, taille limitée ;
    seules des dates, des heures et des catégories connues en sont tirées, jamais de texte libre ni de lien (testé).
43. **Heures de la moto (25/12)** : saisies à la main, aucun nouveau site. Une heure ou un fuseau mal écrits font échouer les tests ; une heure inconnue n'est pas inventée.
44. **Podiums moto (25/12)** : même source, sans clé. Le numéro de pilote n'est utilisé que s'il ne contient que des chiffres (testé) ; nombre de pages lues limité à chaque collecte.
45. **Équipes de France (25/12)** : sources déjà utilisées (ESPN, TheSportsDB) et saisie à la main ; aucune clé ni nouveau site. L'EHF interdit son API aux robots : respecté.
46. **Fiches finies, secours du hand (26/12)** : aucun nouveau site ni clé ; le choix de rubrique reste en mémoire vive, jamais enregistré.
47. **Handball des équipes de France (26/12)** : même source, sans clé ni nouveau site, moins de pages demandées par compétition ; saisie à la main contrôlée par `validate.py`. Une chaîne non confirmée est écrite « à vérifier ».

## 3. Contrôles effectués le 23/12/2026
| Contrôle | Résultat |
|---|---|
| gitleaks, tout l'historique (36 commits) et les fichiers | aucune fuite |
| Adresses e-mail dans l'historique de `main` | seulement des adresses masquées ou de service |
| pip-audit (dépendances Python figées) | aucune faille connue |
| Dépendances JavaScript | aucune (rien pour `npm audit`) |
| Recherche de `innerHTML`, `eval`, `new Function`, `document.write`, `javascript:`, `pickle`, `subprocess`, `yaml.load` | aucune |
| Données publiées (31 fichiers, 3,1 Mo) : clés, e-mails, balises, liens non https | aucun |
| Athlètes publiés (5 171, dont 1 757 juniors) | 8 champs permis seulement ; ni date de naissance, ni âge, ni club, ni photo |
| Fichiers privés en ligne (`.git`, `.env`, `config.yaml`, `CLAUDE.md`, `SECURITE.md`) | introuvables (404) |
| http → https | redirection automatique (301) |
| Blocage des envois de clés (push protection), recherche de secrets, Dependabot | activés ; aucune demande Dependabot ouverte |
| Droits d'accès et saisies piégées (`verifier_appli.js`, parties 4, 5 et 6 quater) | réussis |
| Accessibilité (axe, WCAG AA), 3 parcours, 29 écrans, téléphone de 320 px et ordinateur | aucun défaut |
| Tests du collecteur / contrôles navigateur | 213 / 244 réussis |

Non vérifiable d'ici : les réglages « Actions » du dépôt et la liste des alertes Dependabot (accès refusé à cet outil) ; à regarder par le
propriétaire dans l'onglet **Security**.

## Refaire ce contrôle
```bash
gitleaks git . && gitleaks dir .
pip-audit -r collector/requirements.lock --require-hashes --disable-pip
python -m pytest collector/tests
python collector/build.py --offline && node outils/verifier_appli.js
node outils/verifier_en_ligne.js https://jcdejoannis-cpu.github.io/jayclem-sports/
```
