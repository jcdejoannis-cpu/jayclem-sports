// Haut de l'Agenda et des Résultats : « Mes favoris » (tous, ou un seul à la fois) ou « Tout ». Les filtres (sport, Hommes / Femmes, lieu, amateurs)
// ne servent que dans « Tout » : ils sont rangés dans une fenêtre, derrière le bouton « Filtrer ».
import { h, icone } from '../outils.js';
import { ETAT, sport, nomCourtSport, nomLongSport, estEquipe, cotesDansMesVilles, concerne, familles, amateurUtile, tousLesEvenements,
  suivisDe, nomSuivi, nomCourtSuivi, suiviConnu, sportDuSuivi, estEdf, personnes, idAthlete, rang } from '../modele.js';
import { segment, ouvrirFeuille, vide, lienFavori } from '../composants.js';

/** Sélection de filtre : « tous », un sport (id) ou une famille entière (« fam:<id> »). */
const idFamille = (sel) => (typeof sel === 'string' && sel.startsWith('fam:') ? sel.slice(4) : (sport(sel) || {}).famille || null);

const SANS_FILTRE = { sport: 'tous', genre: 'tous', lieu: 'tous', mois: 1, amateurs: false };
export const nouveauxFiltres = () => ({ vue: null, ...SANS_FILTRE });
/** Tant qu'on n'a rien choisi : mes favoris si j'en ai, sinon tout. */
export const vueCourante = (ctx, f) => f.vue || (ctx.prefs.suivis.length ? 'favoris' : 'tout');

// ---- Un seul favori à la fois : le choix est commun à l'Agenda et aux Résultats, et oublié à la fermeture de l'appli ----
const CHOIX = { id: null, defilement: 0 };
const NB_LIGNES_MIN = 10;
/** Le favori choisi, ou null (« Tous ») ; un favori retiré entre-temps ne compte plus. */
export const favoriChoisi = () => (CHOIX.id && ETAT.prefs.suivis.includes(CHOIX.id) && suiviConnu(CHOIX.id) ? CHOIX.id : null);

/** Un favori vient d'être ajouté : retour à « Tous », pour qu'on le voie. */
export const oublierChoix = () => { CHOIX.id = null; };

/** Vue « Tous » : chaque favori apparaît toujours. Ceux qui ne sont pas dans les mois montrés ont ici leur prochain rendez-vous
 *  (ou leur dernier résultat) ; ceux dont aucune date n'est publiée sont nommés. `evts` va du plus proche au plus lointain. */
export function autresFavoris(ctx, evts, montres, ligne, { titre, sans }) {
  if (favoriChoisi()) return null;
  const absents = ctx.prefs.suivis.filter((id) => suiviConnu(id) && !montres.some((e) => concerne(id, e)));
  const premiers = new Map(absents.map((id) => [id, evts.find((e) => concerne(id, e))]));
  const lignes = evts.filter((e) => [...premiers.values()].includes(e));
  const muets = absents.filter((id) => !premiers.get(id)).map(nomSuivi);
  if (!absents.length) return null;
  return h('section', { class: 'jour autres-favoris' }, [
    lignes.length ? h('h3', { class: 'bandeau', texte: titre }) : null,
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
export function nombreDeMois(evts, mois, moisDe, f) {
  let n = 1;
  while (n < mois.length && evts.filter((e) => mois.indexOf(moisDe(e)) < n).length < NB_LIGNES_MIN) n += 1;
  return n + f.mois - 1;
}

function rangeeFavoris(ctx, f) {
  const connus = ctx.prefs.suivis.filter(suiviConnu);
  if (connus.length < 2) return null;
  const choisi = favoriChoisi();
  const puce = (id, texte, nom) => h('button', { type: 'button', class: 'puce' + (choisi === id ? ' actif' : ''), 'aria-pressed': choisi === id ? 'true' : 'false', 'aria-label': nom,
    'data-favori': id || 'tous', onclick: () => { CHOIX.id = id; f.mois = 1; window.scrollTo(0, 0); ctx.rendre(); } }, [id ? icone(sportDuSuivi(id), 18) : null, h('span', { texte })]);
  const rangee = h('div', { class: 'puces rangee-favoris', role: 'group', 'aria-label': 'Choisir un favori', onscroll: () => { CHOIX.defilement = rangee.scrollLeft; } },
    [puce(null, 'Tous', 'Tous mes favoris'), connus.map((id) => puce(id, nomCourtSuivi(id), nomSuivi(id)))]);
  requestAnimationFrame(() => {  // garde la position, et montre le favori choisi s'il est hors de l'écran
    rangee.scrollLeft = CHOIX.defilement;
    const actif = rangee.querySelector('.actif');
    if (!actif) return;
    const r = rangee.getBoundingClientRect();
    const a = actif.getBoundingClientRect();
    if (a.left < r.left + 16) rangee.scrollLeft += a.left - r.left - 16;
    else if (a.right > r.right - 16) rangee.scrollLeft += a.right - r.right + 16;
  });
  return rangee;
}

/** Sous la liste d'un seul favori : sa fiche (forme, classement, page du club). */
export function lienFicheChoisie() {
  const id = favoriChoisi();
  return id ? h('a', { href: lienFavori(id), class: 'lien-suite' }, [`Fiche : ${nomSuivi(id)}`, icone('suite', 16)]) : null;
}

export function enTeteFavoris(ctx, f, { avecLieu }) {
  const vue = vueCourante(ctx, f);
  const choix = segment('Afficher', [{ id: 'favoris', label: 'Mes favoris', icone: 'coeur' }, { id: 'tout', label: 'Tout', aria: 'Tout, pour mes sports' }], vue,
    (v) => { f.vue = v; f.mois = 1; ctx.rendre(); });
  if (vue === 'favoris') return h('div', { class: 'filtres' }, [h('div', { class: 'filtres-haut' }, choix), rangeeFavoris(ctx, f)]);
  if (f.sport !== 'tous' && !ctx.prefs.sports.some((s) => s === f.sport || 'fam:' + idFamille(s) === f.sport)) f.sport = 'tous';  // sport retiré de mes sports
  const actifs = filtresActifs(f);
  return h('div', { class: 'filtres' }, [
    h('div', { class: 'filtres-haut' }, [choix,
      h('button', { type: 'button', class: 'bouton-filtrer', 'aria-haspopup': 'dialog', onclick: () => ouvrirFiltres(ctx, f, { avecLieu }) }, [icone('filtre', 18), h('span', { texte: 'Filtrer' })])]),
    actifs.length ? h('p', { class: 'filtres-actifs' }, [h('span', { texte: actifs.join(' · ') }),
      h('button', { type: 'button', class: 'lien-effacer', onclick: () => { Object.assign(f, SANS_FILTRE); ctx.rendre(); }, texte: 'Effacer' })]) : null,
  ]);
}

const LIEUX = { dom: 'À domicile', ext: 'À l’extérieur', fr: 'En France', etr: 'À l’étranger' };
function filtresActifs(f) {
  const famille = f.sport.startsWith('fam:') ? familles().find((x) => x.id === f.sport.slice(4)) : null;
  return [f.sport === 'tous' ? null : famille ? famille.nom : nomLongSport(f.sport),
    f.genre === 'tous' ? null : f.genre === 'femmes' ? 'Femmes' : 'Hommes', LIEUX[f.lieu] || null, f.amateurs ? 'Amateurs éloignés' : null].filter(Boolean);
}

function ouvrirFiltres(ctx, f, options) {
  let fermer;
  const zone = h('div', { class: 'zone-filtres' });
  const ctxFeuille = { ...ctx, rendre: () => { ctx.rendre(); dessiner(); } };
  const dessiner = () => zone.replaceChildren(barreFiltres(ctxFeuille, f, options));
  dessiner();
  fermer = ouvrirFeuille('Filtrer', h('div', {}, [zone, h('button', { type: 'button', class: 'bouton-plein large', onclick: () => fermer(), texte: 'Voir la liste' })]),
    { onFermer: () => { const b = document.querySelector('.bouton-filtrer'); if (b) b.focus({ preventScroll: true }); } });
}

/** Écran « Mes favoris » vide : comment en ajouter. */
export function sansFavori(ctx, f) {
  return vide('Vous n’avez pas encore de favori. Touchez un cœur à côté d’une équipe, d’un athlète ou d’une compétition : ses matchs apparaîtront ici.',
    h('div', { class: 'ajouts' }, [h('a', { href: '#suivis', class: 'bouton-plein', texte: 'Choisir mes favoris' }),
      h('button', { type: 'button', class: 'bouton-cadre', onclick: () => { f.vue = 'tout'; ctx.rendre(); }, texte: 'Voir tout' })]));
}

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

function barreFiltres(ctx, f, { avecLieu }) {
  const mesSports = ctx.prefs.sports.filter((s) => sport(s));
  // Une puce par famille ; une famille dont je ne suis qu'un sport garde le nom de ce sport (pas de 2e rangée inutile).
  const groupes = familles().map((fa) => ({ fa, sports: mesSports.filter((s) => (sport(s) || {}).famille === fa.id) })).filter((g) => g.sports.length);
  // Sport sans famille connue (ancien index en cache) : il garde sa propre puce.
  mesSports.filter((s) => !groupes.some((g) => g.sports.includes(s))).forEach((s) => groupes.push({ fa: { id: '?' + s, nom: nomLongSport(s) }, sports: [s] }));
  const valides = new Set(['tous', ...mesSports, ...groupes.filter((g) => g.sports.length > 1).map((g) => 'fam:' + g.fa.id)]);
  if (!valides.has(f.sport)) f.sport = 'tous';
  const courante = idFamille(f.sport);
  const puce = (id, libelle, aria, icn, actif) => h('button', {
    type: 'button', class: 'puce' + (actif ? ' actif' : ''), 'aria-pressed': actif ? 'true' : 'false', 'aria-label': aria,
    onclick: () => { f.sport = id; f.lieu = 'tous'; f.mois = 1; ctx.rendre(); },
  }, [icn ? icone(icn, 18) : null, h('span', { texte: libelle })]);
  const puces = h('div', { class: 'puces', role: 'group', 'aria-label': 'Sport' }, [
    puce('tous', 'Tous', 'Tous mes sports', null, f.sport === 'tous'),
    groupes.map((g) => (g.sports.length === 1
      ? puce(g.sports[0], nomCourtSport(g.sports[0]), nomLongSport(g.sports[0]), g.sports[0], f.sport === g.sports[0])
      : puce('fam:' + g.fa.id, g.fa.nom_court || g.fa.nom, g.fa.nom, g.fa.icone, courante === g.fa.id))),
    h('button', { type: 'button', class: 'puce puce-plus', 'aria-label': 'Ajouter un sport', onclick: () => ajouterSport(ctx, f) }, [icone('plus', 18), h('span', { texte: 'Sport' })]),
  ]);
  const groupe = groupes.find((g) => g.fa.id === courante && g.sports.length > 1);
  const sousPuces = groupe ? h('div', { class: 'puces sous-puces', role: 'group', 'aria-label': 'Sport de la famille ' + groupe.fa.nom }, [
    h('button', { type: 'button', class: 'puce petite' + (f.sport === 'fam:' + groupe.fa.id ? ' actif' : ''), 'aria-pressed': f.sport === 'fam:' + groupe.fa.id ? 'true' : 'false',
      onclick: () => { f.sport = 'fam:' + groupe.fa.id; f.lieu = 'tous'; f.mois = 1; ctx.rendre(); } }, h('span', { texte: 'Tous' })),
    groupe.sports.map((id) => h('button', { type: 'button', class: 'puce petite' + (f.sport === id ? ' actif' : ''), 'aria-pressed': f.sport === id ? 'true' : 'false', 'aria-label': nomLongSport(id),
      onclick: () => { f.sport = id; f.lieu = 'tous'; f.mois = 1; ctx.rendre(); } }, [icone(id, 16), h('span', { texte: nomCourtSport(id) })])),
  ]) : null;
  const genres = segment('Hommes ou femmes', [
    { id: 'tous', label: 'Tous', icone: 'tous', aria: 'Hommes et femmes' },
    { id: 'hommes', label: 'H', icone: 'homme', aria: 'Hommes' },
    { id: 'femmes', label: 'F', icone: 'femme', aria: 'Femmes' },
  ], f.genre, (g) => { f.genre = g; ctx.rendre(); });
  let lieux = null;
  if (avecLieu && f.sport !== 'tous') {
    const opts = estEquipe(f.sport)
      ? [{ id: 'dom', label: 'Dom.', icone: 'maison', aria: 'À domicile, dans mes villes' }, { id: 'ext', label: 'Ext.', icone: 'route', aria: 'À l’extérieur, équipes de mes villes' }, { id: 'tous', label: 'Tous', aria: 'Domicile et extérieur' }]
      : [{ id: 'fr', label: 'France', icone: 'france', aria: 'En France' }, { id: 'etr', label: 'Étranger', icone: 'globe', aria: 'À l’étranger' }, { id: 'tous', label: 'Tous', aria: 'Partout' }];
    lieux = segment(estEquipe(f.sport) ? 'Domicile ou extérieur' : 'En France ou à l’étranger', opts, f.lieu, (l) => { f.lieu = l; ctx.rendre(); });
  }
  // Championnats amateurs éloignés : cachés par défaut (seuls les clubs près de chez moi ou suivis restent), sauf si on les demande.
  const dansSelection = (e) => (f.sport === 'tous' ? mesSports.includes(e.sport) : f.sport.startsWith('fam:') ? idFamille(e.sport) === courante : e.sport === f.sport);
  const amateurs = tousLesEvenements().some((e) => e.niveau === 'amateur' && dansSelection(e) && !amateurUtile(e))
    ? h('button', { type: 'button', class: 'bascule', 'aria-pressed': f.amateurs ? 'true' : 'false', onclick: () => { f.amateurs = !f.amateurs; ctx.rendre(); },
      texte: f.amateurs ? 'Championnats amateurs éloignés : affichés' : 'Championnats amateurs éloignés : masqués' }) : null;
  return h('div', { class: 'filtres' }, [puces, sousPuces, h('div', { class: 'filtres-ligne' }, [genres, lieux]), amateurs]);
}

function ajouterSport(ctx, f) {
  const dispo = ETAT.index.sports.filter((s) => !ctx.prefs.sports.includes(s.id));
  let fermer;
  const contenu = dispo.length
    ? h('ul', { class: 'liste-choix' }, dispo.map((s) => h('li', {}, h('button', { type: 'button', class: 'choix', onclick: () => {
      fermer(); f.sport = s.id; f.lieu = 'tous'; ctx.majPrefs({ sports: ctx.prefs.sports.concat(s.id) });
    } }, [icone(s.id, 22), h('span', { texte: nomLongSport(s.id) }), icone('plus', 18)]))))
    : h('p', { texte: 'Tous les sports sont déjà dans votre liste.' });
  fermer = ouvrirFeuille('Ajouter un sport', h('div', {}, [h('p', { class: 'aide', texte: 'Il apparaîtra dans « Tout », dans l’Agenda et les Résultats.' }), contenu]));
}

/** Garde un événement selon les filtres (et « Tous » = mes sports + mes suivis). */
export function garder(e, f, { avecLieu }) {
  if (f.sport === 'tous') {
    if (!ETAT.prefs.sports.includes(e.sport) && !ETAT.prefs.suivis.some((id) => concerne(id, e))) return false;
  } else if (f.sport.startsWith('fam:')) {
    if (idFamille(e.sport) !== f.sport.slice(4)) return false;
  } else if (e.sport !== f.sport) return false;
  if (e.niveau === 'amateur' && !f.amateurs && !amateurUtile(e)) return false;
  if (f.genre !== 'tous' && e.genre !== f.genre && e.genre !== 'mixte') return false;
  if (avecLieu && f.lieu !== 'tous') {
    if (e.type === 'match') {
      const c = cotesDansMesVilles(e);
      if (f.lieu === 'dom' && !c.dom) return false;
      if (f.lieu === 'ext' && !c.ext) return false;
    } else if ((f.lieu === 'fr') !== Boolean(e.en_france)) return false;
  }
  return true;
}
