// Haut de l'Agenda et des Résultats : une seule rangée (« Mes favoris », puis un bouton par favori), et « + » à côté du titre pour voir
// autre chose (un sport, tous mes sports, ou ajouter un favori). Le choix est commun aux deux onglets. « Filtrer » n'apparaît que hors des favoris.
import { h, icone } from '../outils.js';
import { ETAT, sport, nomCourtSport, nomLongSport, estEquipe, concerne, familles, amateurUtile, tousLesEvenements,
  suivisDe, nomSuivi, nomCourtSuivi, suiviConnu, sportDuSuivi, estEdf, personnes, idAthlete, rang } from '../modele.js';
import { segment, ouvrirFeuille, vide, lienFavori } from '../composants.js';

/** Sélection de filtre : « tous », un sport (id) ou une famille entière (« fam:<id> »). */
const idFamille = (sel) => (typeof sel === 'string' && sel.startsWith('fam:') ? sel.slice(4) : (sport(sel) || {}).famille || null);

const SANS_FILTRE = { genre: 'tous', lieu: 'tous', amateurs: false };
/** Le choix en cours, commun à l'Agenda et aux Résultats, oublié à la fermeture de l'appli. vue : null (automatique), favoris ou sports. */
export const F = { vue: null, sport: 'tous', ...SANS_FILTRE, mois: { agenda: 1, resultats: 1 } };
const SANS_FAVORI = { reste: false };
/** Mes favoris d'abord ; sans aucun favori, toujours mes sports (jamais de page vide). */
export function vueCourante(ctx) {
  if (!ctx.prefs.suivis.length) { SANS_FAVORI.reste = true; return 'sports'; }
  return SANS_FAVORI.reste ? 'sports' : F.vue || 'favoris';
}
/** Premier cœur touché dans une liste : elle reste sous les yeux jusqu'au prochain changement d'écran. */
export const changerEcran = () => { SANS_FAVORI.reste = false; };

/** Un nouveau choix dans la rangée ou dans « Voir autre chose » : on repart du haut de la liste, sans filtre. */
function choisir(ctx, vue, { favori = null, sport: choix = 'tous' } = {}) {
  changerEcran();
  // Sans favori, rien n'est retenu : le jour où j'en ajoute un, mes favoris passent en premier.
  Object.assign(F, { vue: ctx.prefs.suivis.length ? vue : null, sport: choix, ...SANS_FILTRE, mois: { agenda: 1, resultats: 1 } });
  CHOIX.id = favori;
  if (vue === 'sports') CHOIX.defilement = 0;   // le sport choisi est au début de la rangée
  window.scrollTo(0, 0);
  ctx.rendre();
}

// ---- Un seul favori à la fois : le choix est commun à l'Agenda et aux Résultats, et oublié à la fermeture de l'appli ----
const CHOIX = { id: null, defilement: 0 };
const NB_LIGNES_MIN = 10;
/** Le favori choisi, ou null (tous mes favoris) ; un favori retiré entre-temps ne compte plus. */
export const favoriChoisi = () => (CHOIX.id && ETAT.prefs.suivis.includes(CHOIX.id) && suiviConnu(CHOIX.id) ? CHOIX.id : null);

/** Un favori vient d'être ajouté : retour à tous mes favoris, pour qu'on le voie. */
export const oublierChoix = () => { CHOIX.id = null; };

/** « Mes favoris » : chaque favori apparaît toujours. Ceux qui ne sont pas dans les mois montrés ont ici leur prochain rendez-vous
 *  (ou leur dernier résultat) ; ceux dont aucune date n'est publiée sont nommés. `evts` va du plus proche au plus lointain. */
export function autresFavoris(ctx, evts, montres, ligne, { titre, sans }) {
  if (favoriChoisi()) return null;
  const absents = ctx.prefs.suivis.filter((id) => suiviConnu(id) && !montres.some((e) => concerne(id, e)));
  const premiers = new Map(absents.map((id) => [id, evts.find((e) => concerne(id, e))]));
  const lignes = evts.filter((e) => [...premiers.values()].includes(e));
  const muets = absents.filter((id) => !premiers.get(id)).map(nomSuivi);
  if (!absents.length) return null;
  return h('section', { class: 'jour autres-favoris' }, [
    lignes.length ? h('h3', { class: 'titre-liste', texte: titre }) : null,
    lignes.length ? h('ul', { class: 'lignes' }, lignes.map(ligne)) : null,
    muets.length ? h('p', { class: 'aide marge', texte: `${sans} : ${muets.join(', ')}.` }) : null,
  ]);
}

/** Cet événement est-il dans la vue « Mes favoris » ? */
export function dansMesFavoris(e) {
  const seul = favoriChoisi();
  return seul ? concerne(seul, e) : suivisDe(e).length > 0;
}

/** Mois à montrer : assez pour au moins 10 lignes, puis un de plus à chaque « Voir l'agenda de … ». */
export function nombreDeMois(evts, mois, moisDe, demandes) {
  let n = 1;
  while (n < mois.length && evts.filter((e) => mois.indexOf(moisDe(e)) < n).length < NB_LIGNES_MIN) n += 1;
  return n + demandes - 1;
}

const puce = ({ classe = '', actif, nom, texte, ico, action, favori, fin }) => h('button', { type: 'button', class: `puce ${classe}` + (actif ? ' actif' : ''),
  'aria-pressed': actif === undefined ? null : actif ? 'true' : 'false', 'aria-label': nom || null, 'data-favori': favori || null, onclick: action }, [ico ? icone(ico, 18) : null, h('span', { texte }), fin || null]);

/** Nom et icône de ce qu'on regarde hors des favoris : un sport, une famille de sports ou tous mes sports. */
function sportChoisi() {
  if (F.sport === 'tous') return { nom: 'Tous mes sports', ico: 'agenda' };
  const fa = F.sport.startsWith('fam:') ? familles().find((x) => x.id === F.sport.slice(4)) : null;
  return fa ? { nom: fa.nom, ico: fa.icone } : { nom: nomLongSport(F.sport), ico: F.sport };
}

/** La rangée du haut : ce qu'on regarde est toujours en couleur. */
export function enTete(ctx, { avecLieu }) {
  const vue = vueCourante(ctx);
  const aDesFavoris = ctx.prefs.suivis.length > 0;
  if (F.sport !== 'tous' && !ctx.prefs.sports.some((s) => s === F.sport || 'fam:' + idFamille(s) === F.sport)) F.sport = 'tous';  // sport retiré de mes sports
  const boutons = [];
  if (vue === 'sports') {
    const { nom, ico } = sportChoisi();
    const fermable = aDesFavoris || F.sport !== 'tous';
    const retour = aDesFavoris ? 'mes favoris' : 'tous mes sports';
    boutons.push(fermable ? puce({ classe: 'puce-sport', actif: true, nom: `${nom}, revenir à ${retour}`, texte: nom, ico, favori: 'sport', fin: icone('croix', 16), action: () => choisir(ctx, aDesFavoris ? 'favoris' : null) })
      : puce({ classe: 'puce-sport', actif: true, texte: nom, ico, favori: 'sport', action: () => window.scrollTo(0, 0) }));
    boutons.push(h('button', { type: 'button', class: 'puce bouton-filtrer', 'aria-haspopup': 'dialog', onclick: () => ouvrirFiltres(ctx, { avecLieu }) }, [icone('filtre', 18), h('span', { texte: 'Filtrer' })]));
  }
  if (aDesFavoris) {
    const connus = ctx.prefs.suivis.filter(suiviConnu);
    const seul = vue === 'favoris' ? favoriChoisi() : null;
    boutons.push(puce({ classe: 'puce-favoris', actif: vue === 'favoris' && !seul, texte: 'Mes favoris', ico: 'coeur', favori: 'tous', action: () => choisir(ctx, 'favoris') }));
    if (connus.length > 1) boutons.push(...connus.map((id) => puce({ actif: seul === id, nom: nomSuivi(id), texte: nomCourtSuivi(id), ico: sportDuSuivi(id), favori: id, action: () => choisir(ctx, 'favoris', { favori: id }) })));
  }
  const rangee = h('div', { class: 'puces', role: 'group', 'aria-label': 'Ce que je regarde', onscroll: () => { CHOIX.defilement = rangee.scrollLeft; } }, boutons);
  requestAnimationFrame(() => {  // garde la position, et montre le choix en cours s'il est hors de l'écran
    rangee.scrollLeft = CHOIX.defilement;
    const actif = rangee.querySelector('.actif');
    if (!actif) return;
    const r = rangee.getBoundingClientRect();
    const a = actif.getBoundingClientRect();
    if (a.left < r.left + 16) rangee.scrollLeft += a.left - r.left - 16;
    else if (a.right > r.right - 28) rangee.scrollLeft += a.right - r.right + 28;
  });
  const actifs = vue === 'sports' ? filtresActifs(avecLieu) : [];
  return h('div', { class: 'filtres' }, [
    h('div', { class: 'rangee' }, rangee),
    actifs.length ? h('p', { class: 'filtres-actifs' }, [h('span', { texte: actifs.join(' · ') }),
      h('button', { type: 'button', class: 'lien-effacer', onclick: () => { Object.assign(F, SANS_FILTRE); ctx.rendre(); }, texte: 'Effacer' })]) : null,
  ]);
}

/** « + », tout en haut à côté du thème, dans l'Agenda et les Résultats. */
export const boutonAutre = (ctx) => h('button', { type: 'button', class: 'bouton-icone cadre bouton-autre', 'aria-haspopup': 'dialog', 'aria-label': 'Voir autre chose', onclick: () => voirAutreChose(ctx) }, icone('plus', 22));

/** « + » : un sport, plusieurs sports à la fois, ou un nouveau favori. */
function voirAutreChose(ctx) {
  let fermer;
  const mes = ETAT.index.sports.filter((s) => ctx.prefs.sports.includes(s.id));
  const groupes = familles().filter((fa) => mes.filter((s) => s.famille === fa.id).length > 1);
  const enCours = vueCourante(ctx) === 'sports' ? F.sport : null;
  const tuile = (id, texte, ico, nom) => h('button', { type: 'button', class: 'tuile-choix' + (enCours === id ? ' actif' : ''), 'aria-pressed': enCours === id ? 'true' : 'false', 'aria-label': nom || null,
    onclick: () => { fermer(); choisir(ctx, 'sports', { sport: id }); montrerFocus('[data-favori="sport"]'); } }, [icone(ico, 20), h('span', { texte })]);
  const titre = (texte) => h('h3', { class: 'sous-titre-famille', texte });
  fermer = ouvrirFeuille('Voir autre chose', h('div', { class: 'autre-chose' }, [
    titre('Un sport'),
    h('div', { class: 'grille-choix' }, [mes.map((s) => tuile(s.id, nomCourtSport(s.id), s.id, nomLongSport(s.id))),
      h('button', { type: 'button', class: 'tuile-choix tirets', onclick: () => { fermer(); ajouterSport(ctx); } }, [icone('plus', 20), h('span', { texte: 'Autre sport' })])]),
    mes.length > 1 ? titre('Plusieurs sports à la fois') : null,
    mes.length > 1 ? h('div', { class: 'grille-choix' }, [tuile('tous', 'Tous mes sports', 'agenda'), groupes.map((fa) => tuile('fam:' + fa.id, fa.nom, fa.icone))]) : null,
    titre('Une équipe, un athlète, une compétition'),
    h('a', { href: '#suivis', class: 'tuile-choix tirets', onclick: () => fermer() }, [icone('coeur', 20), h('span', { texte: 'Ajouter un favori' })]),
  ]));
}
const montrerFocus = (selecteur) => { const b = document.querySelector(selecteur); if (b) b.focus({ preventScroll: true }); };

/** Sous la liste d'un seul favori : sa fiche (forme, classement, page du club). */
export function lienFicheChoisie() {
  const id = favoriChoisi();
  return id ? h('a', { href: lienFavori(id), class: 'lien-suite' }, [`Fiche : ${nomSuivi(id)}`, icone('suite', 16)]) : null;
}

const LIEUX = { fr: 'En France', etr: 'À l’étranger' };
const filtresActifs = (avecLieu) => [F.genre === 'tous' ? null : F.genre === 'femmes' ? 'Femmes' : 'Hommes', (avecLieu && LIEUX[F.lieu]) || null, F.amateurs ? 'Championnats amateurs' : null].filter(Boolean);

function ouvrirFiltres(ctx, options) {
  let fermer;
  const zone = h('div', { class: 'zone-filtres' });
  const ctxFeuille = { ...ctx, rendre: () => { ctx.rendre(); dessiner(); } };
  const dessiner = () => zone.replaceChildren(barreFiltres(ctxFeuille, options));
  dessiner();
  fermer = ouvrirFeuille(`Filtrer : ${sportChoisi().nom}`, h('div', {}, [zone, h('button', { type: 'button', class: 'bouton-plein large', onclick: () => fermer(), texte: 'Voir la liste' })]),
    { onFermer: () => montrerFocus('.bouton-filtrer') });
}

/** Sans favori : tout est montré, avec cette invitation au-dessus. */
export const invitation = (ctx) => (ctx.prefs.suivis.length ? null : h('p', { class: 'invitation' }, [
  h('a', { href: '#suivis', class: 'lien-suite' }, [icone('coeur', 18), h('span', { texte: 'Choisissez vos favoris' })]), ' pour les voir en premier.']));

/** Mes sports, mais rien à montrer : aucun sport choisi, ou des filtres trop étroits. */
export const rienDansTout = (ctx, texte) => (ctx.prefs.sports.length || !ETAT.parSport.size && ctx.prefs.suivis.length ? vide(texte)
  : vide('Aucun sport n’est choisi.', h('a', { href: '#suivis', class: 'bouton-plein', texte: 'Choisir mes sports' })));

/** Pourquoi cet événement est dans mes favoris, quand les cœurs de la ligne ne le montrent pas déjà. */
export function pourFavori(e) {
  const seul = favoriChoisi();
  const suivis = suivisDe(e, seul ? [seul] : undefined);
  if (e.type === 'match') {
    if (suivis.some((id) => !id.startsWith('comp:'))) return null;   // une des deux équipes a son cœur plein
  } else if (e.statut === 'termine') {
    const place = suivis.filter((id) => !id.startsWith('comp:') && !estEdf(id))
      .map((id) => personnes(e).find((p) => idAthlete(e.sport, p.nom) === id)).filter(Boolean).map((p) => `${p.nom} : ${rang(p.rang)}`);
    if (place.length) return place.join(', ');
  }
  if (seul) return null;  // son nom est déjà en haut de l'écran
  const autres = suivis.filter((id) => !id.startsWith('comp:'));
  return e.type === 'match' ? nomSuivi(suivis[0]) : autres.length ? nomSuivi(autres[0]) + (autres.length > 1 ? ` + ${autres.length - 1}` : '') : null;
}

function barreFiltres(ctx, { avecLieu }) {
  const genres = segment('Hommes ou femmes', [
    { id: 'tous', label: 'Hommes et femmes' },
    { id: 'hommes', label: 'Hommes', icone: 'homme' },
    { id: 'femmes', label: 'Femmes', icone: 'femme' },
  ], F.genre, (g) => { F.genre = g; ctx.rendre(); }, 'segment-large');
  // « En France / À l'étranger » : seulement pour les épreuves (cyclisme, ski, F1…).
  const mesSports = ctx.prefs.sports.filter((s) => sport(s));
  const choisis = F.sport.startsWith('fam:') ? mesSports.filter((s) => 'fam:' + idFamille(s) === F.sport) : [F.sport];
  const lieux = avecLieu && F.sport !== 'tous' && choisis.length && !choisis.some(estEquipe)
    ? segment('En France ou à l’étranger', [{ id: 'tous', label: 'Partout' }, { id: 'fr', label: 'En France', icone: 'france' }, { id: 'etr', label: 'À l’étranger', icone: 'globe' }],
      F.lieu, (l) => { F.lieu = l; ctx.rendre(); }, 'segment-large') : null;
  // Championnats amateurs : cachés par défaut (seuls mes favoris restent), sauf si on les demande.
  const dansSelection = (e) => (F.sport === 'tous' ? mesSports.includes(e.sport) : F.sport.startsWith('fam:') ? 'fam:' + idFamille(e.sport) === F.sport : e.sport === F.sport);
  const amateurs = tousLesEvenements().some((e) => e.niveau === 'amateur' && dansSelection(e) && !amateurUtile(e))
    ? h('button', { type: 'button', class: 'bascule', 'aria-pressed': F.amateurs ? 'true' : 'false', onclick: () => { F.amateurs = !F.amateurs; ctx.rendre(); },
      texte: F.amateurs ? 'Championnats amateurs : affichés' : 'Championnats amateurs : masqués' }) : null;
  return h('div', { class: 'filtres-ligne' }, [genres, lieux, amateurs]);
}

function ajouterSport(ctx) {
  const dispo = ETAT.index.sports.filter((s) => !ctx.prefs.sports.includes(s.id));
  let fermer;
  const contenu = dispo.length
    ? h('ul', { class: 'liste-choix' }, dispo.map((s) => h('li', {}, h('button', { type: 'button', class: 'choix', onclick: () => {
      fermer(); ctx.majPrefs({ sports: ctx.prefs.sports.concat(s.id) }); choisir(ctx, 'sports', { sport: s.id }); montrerFocus('[data-favori="sport"]');
    } }, [icone(s.id, 22), h('span', { texte: nomLongSport(s.id) }), icone('plus', 18)]))))
    : h('p', { texte: 'Tous les sports sont déjà dans votre liste.' });
  fermer = ouvrirFeuille('Ajouter un sport', h('div', {}, [h('p', { class: 'aide', texte: 'Il rejoint « Mes sports », pour l’Agenda et les Résultats.' }), contenu]));
}

/** Garde un événement selon les filtres (et « tous » = mes sports et mes favoris). */
export function garder(e, { avecLieu }) {
  if (F.sport === 'tous') {
    if (!ETAT.prefs.sports.includes(e.sport) && !ETAT.prefs.suivis.some((id) => concerne(id, e))) return false;
  } else if (F.sport.startsWith('fam:')) {
    if (idFamille(e.sport) !== F.sport.slice(4)) return false;
  } else if (e.sport !== F.sport) return false;
  if (e.niveau === 'amateur' && !F.amateurs && !amateurUtile(e)) return false;
  if (F.genre !== 'tous' && e.genre !== F.genre && e.genre !== 'mixte') return false;
  if (avecLieu && F.lieu !== 'tous' && e.type === 'epreuve' && (F.lieu === 'fr') !== Boolean(e.en_france)) return false;
  return true;
}
