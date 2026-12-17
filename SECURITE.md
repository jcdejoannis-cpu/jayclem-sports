# JayClem Sports — rapport de sécurité

**Date :** 17/12/2026, après la première mise en ligne.
**Adresse vérifiée :** https://jcdejoannis-cpu.github.io/jayclem-sports/

Gravités utilisées : **critique** (à corriger tout de suite), **élevée**, **moyenne**, **faible**, **info** (rien à corriger).

## Résumé
| Gravité | Nombre |
|---|---|
| Critique | 0 |
| Élevée | 0 |
| Moyenne | 1 |
| Faible | 2 |
| Info | 4 |

## Points relevés

### Moyenne
1. **Adresse e-mail personnelle visible dans l'historique public.**
   - **Ce qui se passe :** le tout premier commit, « Initial commit », a été créé par GitHub au moment de la création du dépôt.
     Il porte l'adresse e-mail du propriétaire, et tout le monde peut la lire puisque le dépôt est public.
   - **À faire, par le propriétaire :** sur github.com, **Settings → Emails**, cocher **Keep my email addresses private**
     et **Block command line pushes that expose my email**.
   - **Effacer l'adresse déjà publiée :** il faudrait réécrire l'historique (« push forcé »). C'est interdit sans accord explicite
     du propriétaire. Ce n'est pas fait.

### Faible
2. **Pas d'en-têtes de sécurité HTTP sur GitHub Pages.**
   - **Ce qui se passe :** GitHub Pages ne permet pas de choisir ces en-têtes. La politique de sécurité du contenu est donc
     placée dans la page elle-même. Elle bloque tout script et toute ressource venant d'un autre site.
   - **Risque :** un autre site pourrait afficher l'appli dans un cadre, mais l'appli n'a ni compte, ni paiement, ni action sensible.
3. **Collecte dépendante de sites tiers.**
   - **Ce qui se passe :** une source piégée pourrait essayer d'injecter du texte.
   - **Parade :** toute donnée passe par `collector/validate.py`, qui refuse `<`, `>` et les caractères de contrôle, impose
     des listes fermées et limite les longueurs. Les tests contiennent des pièges `<script>`, qui sont rejetés.
   - **ESPN (ajouté le 17/12/2026)** est une API **non officielle**, sans clé : elle peut changer ou disparaître sans prévenir.
     Ses réponses passent par la même validation ; en panne, TheSportsDB puis la collecte précédente prennent le relais.
     Aucune donnée personnelle ni clé n'est envoyée (User-Agent générique).
   - **FFHB (ajouté le 17/12/2026)** : le site officiel du handball n'est pas une API. On lit seulement les blocs JSON de ses
     pages (`json.loads`, ou `ast.literal_eval` qui ne lit que des valeurs et n'exécute jamais de code ; testé), avec une taille
     maximale par page (3 Mo) et par bloc. Si le site change de format, la compétition passe « en panne » et le filet
     « collecte précédente » reprend. Les noms des arbitres présents dans les pages ne sont ni gardés ni publiés.
   - **Liens des clubs** (`clubs.yaml`) : vérifiés à la main, https seulement ; un lien Facebook, Instagram, YouTube, HelloAsso
     ou Score'n'co doit pointer vers ce site-là, sinon le club est rejeté (testé). L'appli ouvre ces liens dans un nouvel
     onglet (`noopener noreferrer`) et ne charge jamais de page de réseau social (testé).

### Info
4. **Dépôt public.** C'est le choix du propriétaire : GitHub Pages n'est gratuit que pour un dépôt public. Le dépôt ne contient
   aucun secret (gitleaks : aucune fuite, sur tout l'historique) et aucune donnée d'utilisateur.
5. **Aucun compte, aucun serveur à nous.**
   - Les préférences restent dans le téléphone. Chaque valeur lue est contrôlée, et les valeurs piégées sont ignorées (testé).
   - La position GPS est utilisée sur le téléphone seulement. Aucune coordonnée n'est envoyée ni gardée (testé).
6. **Robot GitHub (Actions).**
   - **Droits :** lecture seule par défaut. Il ne reçoit le droit de publier que pour l'étape de publication.
   - **Actions :** épinglées sur une version précise (SHA).
   - **Dépendances :** figées avec empreintes, et suivies par Dependabot.
   - **Clés :** les clés éventuelles restent dans les secrets GitHub. Le robot vérifie qu'aucune ne se retrouve dans les fichiers publiés.
7. **Protections GitHub** (alertes Dependabot, protection des secrets). Elles ont été activées par le propriétaire le 17/12.

## Contrôles effectués
| Contrôle | Résultat |
|---|---|
| gitleaks, tout l'historique et les fichiers | aucune fuite |
| pip-audit (dépendances Python) | aucune faille connue (requests 2.34.2 et pytest 9.2.0, mis à jour pour corriger des failles) |
| Recherche de `innerHTML`, `eval`, `new Function` | aucune |
| Politique de sécurité du contenu | `default-src 'self'`, aucune ressource externe |
| Fichiers privés accessibles en ligne (`.env`, `.git`, `config.yaml`, `CLAUDE.md`) | aucun (404) |
| Requêtes vers d'autres sites depuis l'appli | aucune |
| Liens « Regarder » | https uniquement, `noopener noreferrer` |
| Appli en ligne (iPhone, Android, ordinateur, hors ligne) | 55 contrôles réussis (`outils/verifier_en_ligne.js`) |
| Appli locale (`outils/verifier_appli.js`) et tests du collecteur | 83 contrôles et 97 tests réussis |

## Refaire ce contrôle
```bash
gitleaks git . && gitleaks dir .
pip-audit -r collector/requirements.lock
node outils/verifier_en_ligne.js https://jcdejoannis-cpu.github.io/jayclem-sports/
```
