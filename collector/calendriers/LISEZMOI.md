# Calendriers de référence

Un fichier par sport, mis à jour **une fois par an** à la main. Ils servent de filet de sécurité
quand une source en ligne ne couvre pas une épreuve ou est en panne.

Règles :
- une épreuve par entrée : `nom`, `competition_id` (voir `config.yaml`), `debut`, `fin`, `ville`,
  `pays` (code à 3 lettres), et si besoin `genre`, `discipline`, `categorie`, `etapes` ;
- **`date_a_confirmer: true`** tant que la date n'est pas officielle : l'appli affiche alors
  « date à confirmer » ;
- ne jamais inventer : une épreuve dont on ne connaît pas la date n'est pas ajoutée.

Toutes les entrées actuelles ont été saisies le 16/12/2026 à partir du rythme habituel des
saisons ; elles sont donc **à confirmer** avec les calendriers officiels (UCI, FIS, World Aquatics).
Cyclocross : aucune entrée, les dates viennent de l'UCI.
Natation : entrées de secours `seulement_si_absente: true`, ignorées dès que World Aquatics donne le championnat.
