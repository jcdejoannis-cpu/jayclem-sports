// Filtres communs à l'Agenda et aux Résultats : sport (+ ajouter), Hommes / Femmes, lieu.
import { h, icone } from '../outils.js';
import { ETAT, sport, nomCourtSport, nomLongSport, estEquipe, cotesDansMesVilles, concerne, familles, amateurUtile, tousLesEvenements } from '../modele.js';
import { segment, ouvrirFeuille } from '../composants.js';

const LIBELLES_PUCE = { favoris: ['Favoris', 'Mes favoris : équipes, clubs et athlètes suivis'], tous: ['Tous', 'Tous mes sports'] };

/** Sélection de filtre : « tous », « favoris », un sport (id) ou une famille entière (« fam:<id> »). */
const idFamille = (sel) => (typeof sel === 'string' && sel.startsWith('fam:') ? sel.slice(4) : (sport(sel) || {}).famille || null);

export function barreFiltres(ctx, f, { avecLieu, avecFavoris = false }) {
  const mesSports = ctx.prefs.sports.filter((s) => sport(s));
  // Une puce par famille ; une famille dont je ne suis qu'un sport garde le nom de ce sport (pas de 2e rangée inutile).
  const groupes = familles().map((fa) => ({ fa, sports: mesSports.filter((s) => (sport(s) || {}).famille === fa.id) })).filter((g) => g.sports.length);
  // Sport sans famille connue (ancien index en cache) : il garde sa propre puce.
  mesSports.filter((s) => !groupes.some((g) => g.sports.includes(s))).forEach((s) => groupes.push({ fa: { id: '?' + s, nom: nomLongSport(s) }, sports: [s] }));
  const speciales = avecFavoris ? ['favoris', 'tous'] : ['tous'];
  const valides = new Set([...speciales, ...mesSports, ...groupes.filter((g) => g.sports.length > 1).map((g) => 'fam:' + g.fa.id)]);
  if (!valides.has(f.sport)) f.sport = 'tous';
  const courante = idFamille(f.sport);
  const puce = (id, libelle, aria, icn, actif) => h('button', {
    type: 'button', class: 'puce' + (actif ? ' actif' : '') + (id === 'favoris' ? ' puce-favoris' : ''), 'aria-pressed': actif ? 'true' : 'false', 'aria-label': aria,
    onclick: () => { f.sport = id; f.lieu = 'tous'; f.mois = 1; ctx.rendre(); },
  }, [icn ? icone(icn, 18) : null, h('span', { texte: libelle })]);
  const puces = h('div', { class: 'puces', role: 'group', 'aria-label': 'Sport' }, [
    speciales.map((id) => puce(id, LIBELLES_PUCE[id][0], LIBELLES_PUCE[id][1], null, f.sport === id)),
    groupes.map((g) => (g.sports.length === 1
      ? puce(g.sports[0], nomCourtSport(g.sports[0]), nomLongSport(g.sports[0]), g.sports[0], f.sport === g.sports[0])
      : puce('fam:' + g.fa.id, g.fa.nom_court || g.fa.nom, g.fa.nom, g.fa.icone, courante === g.fa.id))),
    h('button', { type: 'button', class: 'puce puce-plus', 'aria-label': 'Ajouter un sport', onclick: () => ajouterSport(ctx, f) }, [icone('plus', 18), h('span', { texte: 'Sport' })]),
  ]);
  requestAnimationFrame(() => { const actif = puces.querySelector('.puce.actif'); if (actif && actif.scrollIntoView) actif.scrollIntoView({ inline: 'nearest', block: 'nearest' }); });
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
  const amateurs = f.sport !== 'favoris' && tousLesEvenements().some((e) => e.niveau === 'amateur' && dansSelection(e) && !amateurUtile(e))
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
  fermer = ouvrirFeuille('Ajouter un sport', h('div', {}, [h('p', { class: 'aide', texte: 'Il apparaîtra dans l’Agenda, les Résultats et l’Accueil.' }), contenu]));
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
