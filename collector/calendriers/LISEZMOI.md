# Calendriers de référence

Un fichier par sport, mis à jour **une fois par an** à la main. Ils servent de filet de sécurité
quand une source en ligne ne couvre pas une épreuve ou est en panne.

Règles :
- une épreuve par entrée : `nom`, `competition_id` (voir `config.yaml`), `debut`, `fin`, `ville`,
  `pays` (code à 3 lettres), et si besoin `genre`, `discipline`, `categorie`, `etapes` ;
- **`date_a_confirmer: true`** tant que la date n'est pas officielle : l'appli affiche alors
  « date à confirmer » ;
- ne jamais inventer : une épreuve dont on ne connaît pas la date n'est pas ajoutée.

Rallye, moto et motocross : à refaire chaque année (novembre-décembre), aucune source gratuite complète. `alias` = mots anglais, sans accent,
qui reconnaissent la course dans TheSportsDB ; notre nom, notre ville et notre pays remplacent alors les siens.
Équipes de France : `matchs` vérifiés à la main (rugby), voir `equipes_de_france.yaml`.
Cyclocross : pas d'épreuve ici, seulement `horaires`, les heures de départ des championnats de France et du monde (décembre).
Cyclisme sur route : simple secours, les dates viennent de l'UCI (comme le cyclocross et le VTT, sans entrée).
Natation : entrées de secours `seulement_si_absente: true`, ignorées dès que World Aquatics donne le championnat.
