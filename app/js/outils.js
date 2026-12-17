// Outils communs. Sécurité : tout texte passe par textContent (jamais innerHTML).
import { CHEMINS } from './icones.js';

/** Crée un élément : h('div', { class: 'x', onclick: fn }, [enfants ou texte]). */
export function h(tag, attrs = {}, enfants = []) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else if (k === 'texte') el.textContent = v;
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  ajouter(el, enfants);
  return el;
}

function ajouter(el, enfants) {
  for (const e of [].concat(enfants)) {
    if (e === null || e === undefined || e === false) continue;
    if (Array.isArray(e)) ajouter(el, e);
    else el.append(e instanceof Node ? e : document.createTextNode(String(e)));
  }
}

const SVG = 'http://www.w3.org/2000/svg';
/** Icône SVG maison (trait simple), toujours décorative : le texte voisin porte le sens. */
export function icone(nom, taille = 20, classe = 'ico') {
  const svg = document.createElementNS(SVG, 'svg');
  for (const [k, v] of Object.entries({ width: taille, height: taille, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor',
    'stroke-width': '1.8', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', focusable: 'false', class: classe })) {
    svg.setAttribute(k, v);
  }
  const p = document.createElementNS(SVG, 'path');
  p.setAttribute('d', CHEMINS[nom] || CHEMINS.point);
  svg.append(p);
  return svg;
}

/** Lien externe sûr : https uniquement, nouvel onglet sans transmettre la page d'origine. */
export function lienExterne(url, texte, classe = 'lien-ext', aria) {
  if (!estHttps(url)) return null;
  return h('a', { href: url, target: '_blank', rel: 'noopener noreferrer', class: classe, 'aria-label': aria }, [texte, icone('sortie', 14)]);
}

export function estHttps(url) {
  try { return typeof url === 'string' && url.length < 300 && new URL(url).protocol === 'https:'; } catch { return false; }
}

/** Même règle que collector/validate.py slug() : « Rapaces de Gap » -> « rapaces-de-gap ». */
export function slug(s) {
  return (String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 48)) || 'x';
}

export function sansAccents(s) {
  return String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
}

// ---- Dates : toujours affichées à l'heure de Paris ----
const FUSEAU = 'Europe/Paris';
const fmt = (o) => new Intl.DateTimeFormat('fr-FR', { timeZone: FUSEAU, ...o });
const F_JOUR = fmt({ year: 'numeric', month: '2-digit', day: '2-digit' });
const F_HEURE = fmt({ hour: '2-digit', minute: '2-digit' });
const F_LONG = fmt({ weekday: 'long', day: 'numeric', month: 'long' });
const F_COURT = fmt({ weekday: 'short', day: 'numeric' });
const F_COURT_MOIS = fmt({ weekday: 'short', day: 'numeric', month: 'short' });
const F_JOUR_MOIS = fmt({ day: 'numeric', month: 'short' });
const F_MOIS = fmt({ month: 'long', year: 'numeric' });
const F_MAJ = fmt({ day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });

export const date = (iso) => new Date(iso);
/** Clé de jour à Paris, ex. « 2026-12-16 » (pour grouper par journée). */
export function cleJour(d) {
  const [j, m, a] = F_JOUR.format(d).split('/');
  return `${a}-${m}-${j}`;
}
export const cleMois = (d) => cleJour(d).slice(0, 7);
export const heure = (d) => F_HEURE.format(d);
/** Les sources sans heure publient minuit UTC : on n'affiche alors que la date. */
export const sansHeure = (iso) => /T00:00:00Z$/.test(iso);

const maj = (s) => s.charAt(0).toUpperCase() + s.slice(1);
export function titreJour(d, maintenant) {
  const k = cleJour(d);
  if (k === cleJour(maintenant)) return "Aujourd'hui, " + F_LONG.format(d);
  const demain = new Date(maintenant.getTime() + 864e5);
  if (k === cleJour(demain)) return 'Demain, ' + F_LONG.format(d);
  return maj(F_LONG.format(d));
}
export function jourCourt(d, maintenant) {
  if (cleJour(d) === cleJour(maintenant)) return 'auj.';
  const memeMois = cleMois(d) === cleMois(maintenant) || Math.abs(d - maintenant) < 20 * 864e5;
  return (memeMois ? F_COURT : F_COURT_MOIS).format(d);
}
export const titreMois = (d) => maj(F_MOIS.format(d));
export const nomMois = (d) => fmt({ month: 'long' }).format(d);
export const dateMaj = (iso) => F_MAJ.format(new Date(iso));

/** « 12–14 mars » pour une épreuve de plusieurs jours, sinon le jour court. */
export function plageDates(debutIso, finIso, maintenant) {
  const d = date(debutIso);
  if (!finIso || cleJour(date(finIso)) === cleJour(d)) return jourCourt(d, maintenant);
  const f = date(finIso);
  const jd = fmt({ day: 'numeric' }).format(d);
  return cleMois(d) === cleMois(f) ? `${jd}–${F_JOUR_MOIS.format(f)}` : `${F_JOUR_MOIS.format(d)} – ${F_JOUR_MOIS.format(f)}`;
}

export const pluriel = (n, un, plusieurs) => `${n} ${n > 1 ? plusieurs : un}`;
