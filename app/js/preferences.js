// Préférences enregistrées sur le téléphone (localStorage), sans compte ni serveur.
// Sécurité : le localStorage peut être modifié à la main ; chaque valeur lue est contrôlée
// (type, format, longueur, liste autorisée). Une valeur invalide est ignorée, jamais exécutée.
const CLE = 'jayclem.preferences.v1';
const ID = /^[a-z0-9][a-z0-9:_-]{0,79}$/;   // identifiants d'équipes, d'athlètes, de compétitions
// Étape 13 (19/12/2026) : « ski » et « cyclisme » sont devenus 6 sports. Les anciens favoris sont convertis (app.js).
export const ANCIENS_SPORTS = { ski: ['ski_alpin', 'biathlon'], cyclisme: ['cyclisme_route', 'cyclocross'] };
export let aEnregistrer = false;  // vrai si lire() a trouvé un réglage supprimé, à effacer du téléphone
const EVT = /^[a-z0-9_.:-]{1,80}$/;         // identifiants de matchs et de courses
const JOUR_UTC = /^20\d\d-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ$/;
export const MAX_PROGRAMME = 100;
const defaut = () => ({ suivis: [], programme: [], theme: 'sombre', bienvenueFaite: false });

const liste = (v, test, max) => (Array.isArray(v) ? [...new Set(v.filter((x) => typeof x === 'string' && test(x)))].slice(0, max) : null);

const dateValide = (s) => typeof s === 'string' && JOUR_UTC.test(s) && !Number.isNaN(Date.parse(s));
/** Un choix de « Mon programme », reconstruit champ par champ ; null si quelque chose ne va pas. */
function unChoix(x) {
  if (!x || typeof x !== 'object') return null;
  const { id, sport, date, fin, nom } = x;
  if (typeof id !== 'string' || !EVT.test(id) || typeof sport !== 'string' || !/^[a-z0-9_]{1,30}$/.test(sport)) return null;
  if (!dateValide(date) || !dateValide(fin) || fin < date || typeof nom !== 'string' || !nom.trim() || nom.length > 120 || /[<>\u0000-\u001f]/.test(nom)) return null;
  return { id, sport, date, fin, nom };
}
/** Ce que le téléphone garde d'un événement choisi. */
export const choixProgramme = (e, nom) => unChoix({ id: e.id, sport: e.sport, date: e.debut, fin: e.fin && e.fin > e.debut ? e.fin : e.debut, nom: nom.replace(/[<>]/g, '').slice(0, 120) });

/** Lit et nettoie les préférences. */
export function lire() {
  const base = defaut();
  let brut;
  try { brut = JSON.parse(localStorage.getItem(CLE) || 'null'); } catch { brut = null; }
  if (!brut || typeof brut !== 'object' || Array.isArray(brut)) return base;
  const p = { ...base };
  aEnregistrer = ['villes', 'rayon', 'sports'].some((x) => x in brut);  // réglages supprimés le 24/12/2026 : ils ne restent pas sur le téléphone
  const suivis = liste(brut.suivis, (s) => ID.test(s), 200);
  if (suivis) p.suivis = suivis;
  if (Array.isArray(brut.programme)) {
    const vus = new Set();
    p.programme = brut.programme.slice(0, 1000).map(unChoix).filter((x) => x && !vus.has(x.id) && vus.add(x.id)).slice(0, MAX_PROGRAMME);
  }
  if (brut.theme === 'clair' || brut.theme === 'sombre') p.theme = brut.theme;
  p.bienvenueFaite = brut.bienvenueFaite === true;
  return p;
}

export function ecrire(p) {
  try { localStorage.setItem(CLE, JSON.stringify(p)); } catch { /* stockage plein ou interdit : l'appli marche quand même */ }
}

export const idValide = (s) => typeof s === 'string' && ID.test(s);
