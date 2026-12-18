// Filtres communs à l'Agenda et aux Résultats : sport (+ ajouter), Hommes / Femmes, lieu.
import { h, icone } from '../outils.js';
import { ETAT, sport, nomCourtSport, nomLongSport, estEquipe, cotesDansMesVilles, concerne } from '../modele.js';
import { segment, ouvrirFeuille } from '../composants.js';

const LIBELLES_PUCE = { favoris: ['Favoris', 'Mes favoris : équipes, clubs et athlètes suivis'], tous: ['Tous', 'Tous mes sports'] };

export function barreFiltres(ctx, f, { avecLieu, avecFavoris = false }) {
  const mesSports = ctx.prefs.sports.filter((s) => sport(s));
  const speciales = avecFavoris ? ['favoris', 'tous'] : ['tous'];
  if (!speciales.includes(f.sport) && !mesSports.includes(f.sport)) f.sport = 'tous';
  const puces = h('div', { class: 'puces', role: 'group', 'aria-label': 'Sport' }, [
    [...speciales, ...mesSports].map((id) => h('button', {
      type: 'button', class: 'puce' + (f.sport === id ? ' actif' : '') + (id === 'favoris' ? ' puce-favoris' : ''), 'aria-pressed': f.sport === id ? 'true' : 'false',
      'aria-label': LIBELLES_PUCE[id] ? LIBELLES_PUCE[id][1] : nomLongSport(id),
      onclick: () => { f.sport = id; f.lieu = 'tous'; f.mois = 1; ctx.rendre(); },
    }, [id === 'tous' ? null : icone(id, 18), h('span', { texte: LIBELLES_PUCE[id] ? LIBELLES_PUCE[id][0] : nomCourtSport(id) })])),
    h('button', { type: 'button', class: 'puce puce-plus', 'aria-label': 'Ajouter un sport', onclick: () => ajouterSport(ctx, f) }, [icone('plus', 18), h('span', { texte: 'Sport' })]),
  ]);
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
  return h('div', { class: 'filtres' }, [puces, h('div', { class: 'filtres-ligne' }, [genres, lieux])]);
}

function ajouterSport(ctx, f) {
  const dispo = ETAT.index.sports.filter((s) => !ctx.prefs.sports.includes(s.id));
  let fermer;
  const contenu = dispo.length
    ? h('ul', { class: 'liste-choix' }, dispo.map((s) => h('li', {}, h('button', { type: 'button', class: 'choix', onclick: () => {
      fermer(); f.sport = s.id; f.lieu = 'tous'; ctx.majPrefs({ sports: ctx.prefs.sports.concat(s.id) });
    } }, [icone(s.id, 22), h('span', { texte: nomLongSport(s.id) }), icone('plus', 18)]))))
    : h('p', { texte: 'Tous les sports sont déjà dans votre liste.' });
  fermer = ouvrirFeuille('Ajouter un sport', h('div', {}, [h('p', { class: 'aide', texte: 'Il apparaîtra dans l’Agenda, les Résultats et l’Accueil.' }), contenu]));
}

/** Garde un événement selon les filtres (et « Tous » = mes sports + mes suivis). */
export function garder(e, f, { avecLieu }) {
  if (f.sport === 'tous') {
    if (!ETAT.prefs.sports.includes(e.sport) && !ETAT.prefs.suivis.some((id) => concerne(id, e))) return false;
  } else if (e.sport !== f.sport) return false;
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
