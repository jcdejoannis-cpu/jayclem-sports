// JayClem Sports : point d'entrée. Routeur par l'adresse (#agenda, #resultats, #equipe-<id>…),
// onglets, en-tête, thème, chargement des sports utiles.
import { h, icone, dateMaj, dateAvecAnnee } from './outils.js';
import { logo } from './logo.js';
import { chargerIndex, chargerSport } from './donnees.js';
import * as P from './preferences.js';
import { ETAT, sport, sportsDesFavoris, assurerAthletes, athletesDuSport, sportsDesAthletesSuivis, ficheDuSuivi, nomSuivi, nomEvenement } from './modele.js';
import { ACTIONS } from './composants.js';
import { oublierChoix, changerEcran, sportsRegardes } from './vues/filtres.js';
import { oublierEchecs } from './vues/classements.js';
import * as agenda from './vues/agenda.js';
import * as programme from './vues/programme.js';
import * as resultats from './vues/resultats.js';
import * as suivis from './vues/suivis.js';
import * as fiches from './vues/fiches.js';

const ONGLETS = [
  { id: 'agenda', label: 'Agenda', icone: 'agenda', vue: agenda },
  { id: 'programme', label: 'Programme', icone: 'programme', vue: programme },
  { id: 'resultats', label: 'Résultats', icone: 'resultats', vue: resultats },
  { id: 'suivis', label: 'Mes favoris', icone: 'coeur', vue: suivis },
];
const FICHES = ['competition', 'equipe', 'athlete', 'epreuve'];
const JOURS_ANCIEN = 2;   // le robot passe toutes les 3 h : au-delà, quelque chose ne va pas (robot arrêté ou téléphone hors connexion)
const UI = { dernierOnglet: 'agenda', historique: 0 };

const $ = (id) => document.getElementById(id);

// ---- Route ----
function lireRoute() {
  let brut = '';
  try { brut = decodeURIComponent(location.hash.slice(1) || ''); } catch { /* adresse mal formée (« %E0 ») : l'Agenda */ }
  if (/^bienvenue(-[123])?$/.test(brut)) return { type: 'onglet', onglet: ONGLETS.find((o) => o.id === 'suivis') };  // ancien premier écran, dans « Mes favoris » depuis l'étape 26
  const onglet = ONGLETS.find((o) => o.id === brut);
  if (onglet) return { type: 'onglet', onglet };
  const m = brut.match(/^([a-z]+)-(.{1,80})$/);
  if (m && m[1] === 'favori' && /^[A-Za-z0-9:_.-]+$/.test(m[2])) {  // anciens liens partagés #favori-<id> : la fiche du favori
    return m[2] === 'tous' ? { type: 'onglet', onglet: ONGLETS.find((o) => o.id === 'suivis') } : { type: 'fiche', ...ficheDuSuivi(m[2]) };
  }
  if (m && FICHES.includes(m[1]) && /^[A-Za-z0-9:_.-]+$/.test(m[2])) return { type: 'fiche', genre: m[1], id: m[2] };
  return { type: 'onglet', onglet: ONGLETS[0] };  // dont #accueil : ancien premier onglet, encore l'adresse d'ouverture des applis installées
}

export function aller(hash) {
  if (location.hash === hash) rendre(); else location.hash = hash;
}

// ---- Préférences ----
export function majPrefs(patch) {
  Object.assign(ETAT.prefs, patch);
  P.ecrire(ETAT.prefs);
  appliquerTheme();
  chargerUtiles().then(rendre);
  rendre();
}

export function basculerSuivi(id) {
  if (!P.idValide(id)) return;
  const avant = ETAT.prefs.suivis;
  const retire = avant.includes(id);
  if (!retire && avant.length >= 200) { annoncer('200 favoris au plus : retirez-en un d’abord.'); return; }
  if (!retire) oublierChoix();
  majPrefs({ suivis: retire ? avant.filter((x) => x !== id) : avant.concat(id) });
  annoncer(`${nomSuivi(id)} : ${retire ? 'retiré de' : 'ajouté à'} mes favoris`, retire ? () => {
    if (!ETAT.prefs.suivis.includes(id)) {  // remis à sa place d'origine
      const s = ETAT.prefs.suivis.slice();
      s.splice(avant.indexOf(id), 0, id);
      majPrefs({ suivis: s });
    }
  } : null);
}
/** « Ajouter à mon programme » : ajoute un match ou une course à « Mon programme », ou l'en retire. `e` : l'événement, ou le choix déjà enregistré. */
function basculerProgramme(e) {
  const avant = ETAT.prefs.programme;
  const deja = avant.find((x) => x.id === e.id);
  if (deja) {
    majPrefs({ programme: avant.filter((x) => x !== deja) });
    annoncer('Retiré de mon programme', () => { if (!ETAT.prefs.programme.some((x) => x.id === deja.id)) majPrefs({ programme: ETAT.prefs.programme.concat(deja) }); });
    return;
  }
  if (avant.length >= P.MAX_PROGRAMME) { annoncer(`${P.MAX_PROGRAMME} événements au plus : retirez-en un d’abord.`); return; }
  const choix = P.choixProgramme(e, nomEvenement(e));
  if (!choix) return;
  majPrefs({ programme: avant.concat(choix) });
  annoncer('Ajouté à mon programme', () => majPrefs({ programme: ETAT.prefs.programme.filter((x) => x.id !== choix.id) }));
}
ACTIONS.basculerSuivi = basculerSuivi;
ACTIONS.basculerProgramme = basculerProgramme;
ACTIONS.annoncer = (texte) => annoncer(texte);

// ---- Petit message en bas de l'écran (« retiré de mes favoris », avec « Annuler ») ----
let minuterie = 0;
function annoncer(texte, annuler) {
  const zone = $('message');
  const cacher = () => { zone.hidden = true; $('message-texte').textContent = ''; $('message-action').replaceChildren(); };
  clearTimeout(minuterie);
  $('message-texte').textContent = texte;
  $('message-action').replaceChildren(...(annuler ? [h('button', { type: 'button', class: 'message-annuler', onclick: () => { cacher(); annuler(); }, texte: 'Annuler' })] : []));
  zone.hidden = false;
  minuterie = setTimeout(cacher, annuler ? 6000 : 2500);
}

function appliquerTheme() {
  const sombre = ETAT.prefs.theme === 'sombre';
  document.documentElement.dataset.theme = ETAT.prefs.theme;
  document.querySelector('meta[name="theme-color"]').setAttribute('content', sombre ? '#101113' : '#ffffff');
}

async function chargerUtiles() {
  const attendus = [...new Set([...sportsDesFavoris(), ...sportsRegardes(), ...ETAT.prefs.programme.map((x) => x.sport)])].filter((id) => !ETAT.parSport.has(id));
  await Promise.all(attendus.map(async (id) => {
    const sport = ETAT.index.sports.find((s) => s.id === id);
    try {
      ETAT.parSport.set(id, await chargerSport(sport));
      ETAT.enErreur.delete(id);
    } catch {
      ETAT.enErreur.add(id);
    }
  }));
  const programmeAJour = programme.actualiser(ETAT.prefs.programme);
  if (JSON.stringify(programmeAJour) !== JSON.stringify(ETAT.prefs.programme)) { ETAT.prefs.programme = programmeAJour; P.ecrire(ETAT.prefs); }
  const listes = await Promise.all(sportsDesAthletesSuivis().map(assurerAthletes));
  return attendus.length > 0 || listes.some(Boolean);
}

/** Une fiche ouverte depuis un lien partagé peut concerner un sport pas encore chargé. */
function sportsDeLaRoute(route) {
  if (route.type !== 'fiche') return [];
  const { genre, id } = route;
  if (genre === 'competition') { const c = ETAT.index.competitions.find((x) => x.id === id); return c ? [c.sport] : []; }
  if (id.startsWith('edf-')) return [id.split('-')[1]];
  if (genre === 'equipe' || genre === 'athlete') return [id.split(':')[0]];
  return ETAT.index.sports.map((s) => s.id); // épreuve : on ne sait pas d'avance, on charge tout
}

async function chargerPourRoute() {
  if (!ETAT.index) return;
  const route = lireRoute();
  const manquants = sportsDeLaRoute(route).filter((id) => !ETAT.parSport.has(id) && ETAT.index.sports.some((s) => s.id === id));
  const athletes = route.type === 'fiche' && route.genre === 'athlete' ? await assurerAthletes(route.id.split(':')[0]) : false;
  if (!manquants.length) { if (athletes) rendre(); return; }
  await Promise.all(manquants.map(async (id) => {
    try { ETAT.parSport.set(id, await chargerSport(ETAT.index.sports.find((s) => s.id === id))); } catch { ETAT.enErreur.add(id); }
  }));
  rendre();
}

// ---- Affichage ----
const charger = () => chargerUtiles().then((change) => { if (change) rendre(); });
const ctx = () => ({ prefs: ETAT.prefs, majPrefs, basculerSuivi, aller, rendre, retour, charger });

function retour() {
  if (UI.historique > 0) history.back(); else aller('#' + UI.dernierOnglet);
}

function rendreNav(actif) {
  $('nav').replaceChildren(
    h('a', { href: '#agenda', class: 'marque', 'aria-label': 'JayClem Sports, agenda' }, logo('logo-ordi')),
    h('ul', { class: 'onglets' }, ONGLETS.map((o) => h('li', {}, h('a', {
      href: '#' + o.id, class: 'onglet' + (o.id === actif ? ' actif' : ''), 'aria-current': o.id === actif ? 'page' : null,
    }, [icone(o.icone, 22), h('span', { texte: o.label })])))),
  );
}

function rendreEntete(vue, enFiche) {
  const theme = ETAT.prefs.theme === 'sombre';
  const boutonTheme = h('button', { type: 'button', class: 'bouton-icone cadre', 'aria-label': theme ? 'Passer en mode clair' : 'Passer en mode sombre',
    onclick: () => majPrefs({ theme: theme ? 'clair' : 'sombre' }) }, icone(theme ? 'soleil' : 'lune', 22));
  if (enFiche) {
    $('entete').replaceChildren(h('div', { class: 'entete-fiche' }, [
      h('button', { type: 'button', class: 'retour', onclick: retour }, [icone('retour', 20), h('span', { texte: vue.retourLabel || 'Retour' })]),
      vue.action || null,
    ]), ...(vue.tete ? [vue.tete] : []));
    return;
  }
  $('entete').replaceChildren(h('div', { class: 'entete-haut' }, [
    logo('logo-mobile'),
    h('div', { class: 'entete-titres' }, h('h1', { class: 'titre-1', texte: vue.titre })),
    h('div', { class: 'entete-boutons' }, [vue.bouton || null, boutonTheme]),
  ]), ...(vue.filtres ? [vue.filtres] : []));
}

/** Au clavier, le cœur (le bouton « Ajouter à mon programme » ou le favori choisi) qu'on vient de toucher garde la sélection après le nouveau dessin de l'écran. */
function positionCoeur() {
  const cle = (x) => x.dataset.coeur || x.dataset.voir || x.dataset.favori;
  const id = document.activeElement && document.activeElement.dataset ? cle(document.activeElement) : null;
  if (!id) return null;
  const memes = () => [...document.querySelectorAll('[data-coeur], [data-voir], [data-favori]')].filter((x) => cle(x) === id);
  const rangCoeur = memes().indexOf(document.activeElement);
  return () => { const c = memes()[rangCoeur]; if (c) c.focus({ preventScroll: true }); };
}

let rendu = 0;
export function rendre() {
  if (!ETAT.index) return;
  ETAT.maintenant = new Date();
  const route = lireRoute();
  const coeurActif = positionCoeur();
  let vue;
  let actif = UI.dernierOnglet;
  if (route.type === 'fiche') {
    vue = fiches.rendre(ctx(), route.genre, route.id, UI.dernierOnglet);
  } else {
    actif = route.onglet.id;
    UI.dernierOnglet = actif;
    vue = route.onglet.vue.rendre(ctx());
  }
  rendreNav(actif);
  rendreEntete(vue, route.type === 'fiche');
  const ancien = ETAT.index.genereLe && ETAT.maintenant - new Date(ETAT.index.genereLe) > JOURS_ANCIEN * 864e5
    ? h('p', { class: 'perime', role: 'status', texte: `Ces données datent du ${dateAvecAnnee(ETAT.index.genereLe)} : des matchs et des résultats récents peuvent manquer. Vérifiez votre connexion.` }) : null;
  const pied = h('footer', { class: 'pied' }, [
    vue.contenu.querySelector('.a-verifier') ? h('p', { class: 'tv-note', texte: 'Programme TV à vérifier auprès de la chaîne.' }) : null,
    ETAT.index.genereLe ? h('p', { texte: `Données mises à jour le ${dateMaj(ETAT.index.genereLe)}.` }) : null,
    ETAT.enErreur.size ? h('p', { class: 'alerte', texte: 'Certaines données n’ont pas pu être chargées. Vérifiez votre connexion.' }) : null,
  ]);
  const zone = $('contenu');
  if (vue.contenu.parentNode === zone) {  // « Mes favoris » déjà à l'écran : on n'y touche pas, une saisie est peut-être en cours
    while (zone.lastChild !== vue.contenu) zone.lastChild.remove();
    zone.append(pied);
  } else zone.replaceChildren(...[ancien, vue.contenu, pied].filter(Boolean));
  if (coeurActif) coeurActif();
  document.title = (vue.titreDoc || vue.titre) + ' · JayClem Sports';
  rendu += 1;
}

window.addEventListener('hashchange', () => {
  UI.historique += 1;
  changerEcran();
  oublierEchecs();
  rendre();
  chargerPourRoute();
  const c = $('contenu');
  c.scrollTop = 0;
  window.scrollTo(0, 0);
  if (rendu > 1) c.focus({ preventScroll: true });
});

/** Depuis le 18/12/2026, une équipe féminine a son propre identifiant (« hand:conv-gap-champsaur-n3tf-f »).
 *  Un suivi enregistré avant, qui ne correspond qu'à une équipe féminine, est converti une fois pour toutes. */
function convertirSuivisFeminins() {
  const connues = new Set(ETAT.index.equipes.map((e) => e.id));
  let change = false;
  const suivis = ETAT.prefs.suivis.map((id) => {
    if (connues.has(id) || !/^[a-z]+:[a-z0-9-]+$/.test(id) || !connues.has(id + '-f')) return id;
    change = true;
    return id + '-f';
  });
  if (change) { ETAT.prefs.suivis = [...new Set(suivis)]; P.ecrire(ETAT.prefs); }
}

/** Étape 13 : anciens suivis « ski » et « cyclisme » (sport coupé en trois) convertis une fois, sans rien perdre.
 *  Un athlète suivi garde son suivi dans chaque nouveau sport où il figure (liste officielle ou résultats) ;
 *  introuvable partout, il passe au sport principal (ski alpin, route). Sans réseau, on réessaie au prochain démarrage. */
const CANDIDATS = { ski: ['biathlon', 'ski_nordique', 'ski_alpin'], cyclisme: ['cyclocross', 'vtt', 'cyclisme_route'] };
async function convertirAnciensSports() {
  const anciens = ETAT.prefs.suivis.filter((id) => /^(ski|cyclisme):|^edf-(ski|cyclisme)-[hfm]$/.test(id));
  if (!anciens.length) return;
  const sportsCandidats = [...new Set(Object.values(CANDIDATS).flat())].filter((s) => sport(s));
  await Promise.all(sportsCandidats.map(assurerAthletes));
  const prets = sportsCandidats.every((s) => ETAT.athletes.has(s) || !sport(s).athletes);
  const suivis = ETAT.prefs.suivis.flatMap((id) => {
    const edf = id.match(/^edf-(ski|cyclisme)-([hfm])$/);
    if (edf) return P.ANCIENS_SPORTS[edf[1]].map((s) => `edf-${s}-${edf[2]}`);
    const ath = id.match(/^(ski|cyclisme):(.+)$/);
    if (!ath) return [id];
    if (!prets) return [id];  // listes pas encore chargées : conversion au prochain démarrage
    const trouves = CANDIDATS[ath[1]].filter((s) => athletesDuSport(s).some((a) => a.id === `${s}:${ath[2]}`));
    return (trouves.length ? trouves : [CANDIDATS[ath[1]][2]]).map((s) => `${s}:${ath[2]}`);
  });
  ETAT.prefs.suivis = [...new Set(suivis)].filter(P.idValide).slice(0, 200);
  P.ecrire(ETAT.prefs);
}

async function demarrer() {
  try {
    ETAT.index = await chargerIndex();
  } catch {
    $('contenu').replaceChildren(h('div', { class: 'vide' }, [
      h('h1', { class: 'titre-1', texte: 'JayClem Sports' }),
      h('p', { texte: 'Impossible de charger les matchs. Vérifiez votre connexion, puis réessayez.' }),
      h('button', { type: 'button', class: 'bouton-plein', onclick: () => location.reload(), texte: 'Réessayer' }),
    ]));
    return;
  }
  ETAT.prefs = P.lire();
  ETAT.prefs.programme = ETAT.prefs.programme.filter((x) => sport(x.sport));
  convertirSuivisFeminins();
  await convertirAnciensSports();
  if (P.aEnregistrer) P.ecrire(ETAT.prefs);  // ancienne ville et anciens sports effacés
  if (!ETAT.prefs.bienvenueFaite && lireRoute().onglet === ONGLETS[0]) {  // tout premier lancement : on choisit ses favoris ; ensuite, toujours l'Agenda
    ETAT.prefs.bienvenueFaite = true;
    P.ecrire(ETAT.prefs);
    history.replaceState(null, '', '#suivis');
  }
  appliquerTheme();
  rendre();
  await Promise.all([chargerUtiles(), chargerPourRoute()]);
  rendre();
}

if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
  // Nouvelle version de l'appli : appliquée tout de suite à l'ouverture, sauf si on a déjà commencé à s'en servir.
  let servi = !navigator.serviceWorker.controller;
  for (const geste of ['pointerdown', 'keydown']) window.addEventListener(geste, () => { servi = true; }, { once: true, passive: true });
  navigator.serviceWorker.addEventListener('controllerchange', () => { if (!servi) { servi = true; location.reload(); } });
  navigator.serviceWorker.register('sw.js').catch(() => {});
}
// Appli restée ouverte en arrière-plan : après 30 minutes d'absence, on relit les derniers matchs et résultats.
let cachee = 0;
document.addEventListener('visibilitychange', () => {
  if (document.hidden) cachee = Date.now(); else if (cachee && Date.now() - cachee > 30 * 60000) location.reload();
});
demarrer();
