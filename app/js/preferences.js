// Préférences enregistrées sur le téléphone (localStorage), sans compte ni serveur.
// Sécurité : le localStorage peut être modifié à la main ; chaque valeur lue est contrôlée
// (type, format, longueur, liste autorisée). Une valeur invalide est ignorée, jamais exécutée.
const CLE = 'jayclem.preferences.v1';
const ID = /^[a-z0-9][a-z0-9:_-]{0,79}$/;   // identifiants d'équipes, d'athlètes, de compétitions
const NOM_VILLE = /^[\p{L}0-9' .-]{1,40}$/u;
export const BLOCS = ['auj', 'rdv', 'res', 'pres'];
export const RAYONS = [0, 30, 60, 100];   // km autour de mes villes pour « près de chez moi » (0 = ma ville seulement)
// Étape 13 (19/12/2026) : « ski » et « cyclisme » sont devenus 6 sports. Les anciens réglages sont convertis.
export const ANCIENS_SPORTS = { ski: ['ski_alpin', 'biathlon'], cyclisme: ['cyclisme_route', 'cyclocross'] };
export let sportsConvertis = false;  // vrai si lire() a converti d'anciens sports (à enregistrer)
const convertirSports = (v) => {
  if (!Array.isArray(v) || !v.some((s) => Object.hasOwn(ANCIENS_SPORTS, s))) return v;
  sportsConvertis = true;
  return v.flatMap((s) => (Object.hasOwn(ANCIENS_SPORTS, s) ? ANCIENS_SPORTS[s] : [s]));
};

export function defaut(sportsParDefaut) {
  return { villes: ['Gap'], rayon: 60, sports: sportsParDefaut.slice(0, 12), suivis: [], theme: 'sombre',
    ordre: BLOCS.slice(), masques: [], bienvenueFaite: false };
}

const liste = (v, test, max) => (Array.isArray(v) ? [...new Set(v.filter((x) => typeof x === 'string' && test(x)))].slice(0, max) : null);

/** Lit et nettoie les préférences. `connus` = listes fermées issues des données (villes, sports). */
export function lire(connus) {
  const base = defaut(connus.sportsParDefaut);
  let brut;
  try { brut = JSON.parse(localStorage.getItem(CLE) || 'null'); } catch { brut = null; }
  if (!brut || typeof brut !== 'object' || Array.isArray(brut)) return base;
  const p = { ...base };
  const villes = liste(brut.villes, (v) => NOM_VILLE.test(v) && connus.villes.has(v), 6);
  if (villes && villes.length) p.villes = villes;
  const sports = liste(convertirSports(brut.sports), (s) => connus.sports.has(s), 20);
  if (sports) p.sports = sports;
  const suivis = liste(brut.suivis, (s) => ID.test(s), 200);
  if (suivis) p.suivis = suivis;
  if (RAYONS.includes(brut.rayon)) p.rayon = brut.rayon;
  if (brut.theme === 'clair' || brut.theme === 'sombre') p.theme = brut.theme;
  const ordre = liste(brut.ordre, (b) => BLOCS.includes(b), 4);
  if (ordre && ordre.length === BLOCS.length) p.ordre = ordre;
  const masques = liste(brut.masques, (b) => BLOCS.includes(b), 4);
  if (masques) p.masques = masques;
  p.bienvenueFaite = brut.bienvenueFaite === true;
  return p;
}

export function ecrire(p) {
  try { localStorage.setItem(CLE, JSON.stringify(p)); } catch { /* stockage plein ou interdit : l'appli marche quand même */ }
}

export const idValide = (s) => typeof s === 'string' && ID.test(s);
