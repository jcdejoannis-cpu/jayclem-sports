// Préférences enregistrées sur le téléphone (localStorage), sans compte ni serveur.
// Sécurité : le localStorage peut être modifié à la main ; chaque valeur lue est contrôlée
// (type, format, longueur, liste autorisée). Une valeur invalide est ignorée, jamais exécutée.
const CLE = 'jayclem.preferences.v1';
const ID = /^[a-z0-9][a-z0-9:_-]{0,79}$/;   // identifiants d'équipes, d'athlètes, de compétitions
// Étape 13 (19/12/2026) : « ski » et « cyclisme » sont devenus 6 sports. Les anciens réglages sont convertis.
export const ANCIENS_SPORTS = { ski: ['ski_alpin', 'biathlon'], cyclisme: ['cyclisme_route', 'cyclocross'] };
export let aEnregistrer = false;  // vrai si lire() a converti d'anciens sports, ou trouvé l'ancienne ville (à effacer du téléphone)
const convertirSports = (v) => {
  if (!Array.isArray(v) || !v.some((s) => Object.hasOwn(ANCIENS_SPORTS, s))) return v;
  aEnregistrer = true;
  return v.flatMap((s) => (Object.hasOwn(ANCIENS_SPORTS, s) ? ANCIENS_SPORTS[s] : [s]));
};

export function defaut(sportsParDefaut) {
  return { sports: sportsParDefaut.slice(0, 12), suivis: [], theme: 'sombre', bienvenueFaite: false };
}

const liste = (v, test, max) => (Array.isArray(v) ? [...new Set(v.filter((x) => typeof x === 'string' && test(x)))].slice(0, max) : null);

/** Lit et nettoie les préférences. `connus` = listes fermées issues des données (sports). */
export function lire(connus) {
  const base = defaut(connus.sportsParDefaut);
  let brut;
  try { brut = JSON.parse(localStorage.getItem(CLE) || 'null'); } catch { brut = null; }
  if (!brut || typeof brut !== 'object' || Array.isArray(brut)) return base;
  const p = { ...base };
  if ('villes' in brut || 'rayon' in brut) aEnregistrer = true;  // réglages supprimés le 24/12/2026 : ils ne restent pas sur le téléphone
  const sports = liste(convertirSports(brut.sports), (s) => connus.sports.has(s), 20);
  if (sports) p.sports = sports;
  const suivis = liste(brut.suivis, (s) => ID.test(s), 200);
  if (suivis) p.suivis = suivis;
  if (brut.theme === 'clair' || brut.theme === 'sombre') p.theme = brut.theme;
  p.bienvenueFaite = brut.bienvenueFaite === true;
  return p;
}

export function ecrire(p) {
  try { localStorage.setItem(CLE, JSON.stringify(p)); } catch { /* stockage plein ou interdit : l'appli marche quand même */ }
}

export const idValide = (s) => typeof s === 'string' && ID.test(s);
