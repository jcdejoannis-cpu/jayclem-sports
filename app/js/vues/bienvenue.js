// Premier lancement : un seul écran, une seule question (« Quelles équipes aimez-vous ? »).
// Une recherche unique (équipe, équipe de France, athlète, compétition) et quelques propositions près de chez soi.
import { nomPays } from '../pays.js';
import { h, icone } from '../outils.js';
import { ETAT, nomSport, nomLongSport, nomEdf, nomSuivi, suiviConnu, sportDuSuivi, estEquipe, cherche, GENRE_EDF, procheDeMesVilles,
  athletesDuSport, sportsAvecAthletes, assurerAthletes } from '../modele.js';
import { choisirVille } from './choisir.js';

const MAX_SAISIE = 40;
const MAX_RESULTATS = 20;
const MAX_PROCHES = 8;
const EDF_PROPOSEES = ['edf-foot-h', 'edf-rugby-h', 'edf-hand-h', 'edf-hand-f', 'edf-biathlon-f'];
const COMPETITIONS_PROPOSEES = ['ligue1', 'top14', 'f1', 'motogp'];

const detail = (...morceaux) => morceaux.filter(Boolean).join(' · ');
const ligneEquipe = (e) => ({ id: e.id, nom: e.nom, detail: detail(nomSport(e.sport), e.genre === 'femmes' ? 'Femmes' : null, e.ville) });
const ligneEdf = (e) => ({ id: e.id, nom: nomEdf(e.id), detail: detail(nomLongSport(e.sport), e.genre === 'm' ? 'Pilotes' : GENRE_EDF[e.genre], estEquipe(e.sport) ? null : 'tous les Français') });
const ligneCompetition = (c) => ({ id: 'comp:' + c.id, nom: c.nom, detail: detail(nomSport(c.sport), c.genre === 'femmes' ? 'Femmes' : null, 'Compétition') });
const ligneAthlete = (a) => ({ id: a.id, nom: a.nom, detail: detail(nomSport(a.sport), nomPays(a.nation)) });

function propositions() {
  const proches = ETAT.index.equipes.map((e) => ({ e, p: procheDeMesVilles(e.ville) })).filter((x) => x.p)
    .sort((a, b) => a.p.km - b.p.km || a.e.nom.localeCompare(b.e.nom, 'fr')).slice(0, MAX_PROCHES).map((x) => ligneEquipe(x.e));
  const dansLOrdre = (ids, liste) => ids.map((id) => liste.find((x) => x.id === id)).filter(Boolean);
  return [
    { proche: true, items: proches },
    { titre: 'Équipes de France', items: dansLOrdre(EDF_PROPOSEES, ETAT.index.equipesDeFrance).map(ligneEdf) },
    { titre: 'Grandes compétitions', items: dansLOrdre(COMPETITIONS_PROPOSEES, ETAT.index.competitions).map(ligneCompetition) },
  ];
}

/** Recherche dans les listes connues (rien n'est envoyé à un serveur)  ; les équipes et compétitions, puis les athlètes. */
function resultats(q) {
  const connu = (s) => ETAT.index.sports.some((x) => x.id === s);
  const tous = [
    ...ETAT.index.equipes.map((e) => ({ ...ligneEquipe(e), texte: `${e.nom} ${e.ville || ''}` })),
    ...ETAT.index.equipesDeFrance.filter((e) => connu(e.sport)).map((e) => ({ ...ligneEdf(e), texte: `${nomEdf(e.id)} équipe de France ${nomLongSport(e.sport)}` })),
    ...ETAT.index.competitions.filter((c) => connu(c.sport)).map((c) => ({ ...ligneCompetition(c), texte: `${c.nom} ${nomLongSport(c.sport)}` })),
    ...sportsAvecAthletes().flatMap((s) => athletesDuSport(s.id)).map((a) => ({ ...ligneAthlete(a), texte: a.nom, athlete: true })),
  ];
  const rang = (x) => (x.athlete ? 2 : 0) + (cherche(q, x.nom.slice(0, q.length)) ? 0 : 1);
  return tous.filter((x) => cherche(q, x.texte)).sort((a, b) => rang(a) - rang(b)).slice(0, MAX_RESULTATS);
}

let VUE = null;   // l'écran affiché : gardé d'un dessin à l'autre, pour ne jamais couper une saisie en cours

export function rendre(ctx) {
  if (!VUE || !VUE.contenu.isConnected) VUE = creer(ctx);
  VUE.maj();
  return VUE;
}

function creer(ctx) {
  const finir = () => {
    // Les sports de mes favoris rejoignent « mes sports », seulement au tout premier lancement.
    const sports = ctx.prefs.bienvenueFaite ? ctx.prefs.sports
      : [...new Set([...ctx.prefs.sports, ...ctx.prefs.suivis.map(sportDuSuivi).filter((s) => ETAT.index.sports.some((x) => x.id === s))])];
    ctx.majPrefs({ bienvenueFaite: true, sports });
    ctx.aller('#accueil');
  };
  const changerVille = () => choisirVille(ctx, { titre: 'Ma ville', choisir: (nom) =>
    ctx.majPrefs({ villes: ctx.prefs.bienvenueFaite ? [nom, ...ctx.prefs.villes].slice(0, 6) : [nom] }) });
  const ligne = (x) => {
    const on = ctx.prefs.suivis.includes(x.id);
    return h('li', {}, h('button', { type: 'button', class: 'coche-ligne', role: 'checkbox', 'aria-checked': on ? 'true' : 'false', 'data-favori': x.id, onclick: () => ctx.basculerSuivi(x.id, { discret: true }) }, [
      icone(sportDuSuivi(x.id), 22),
      h('span', { class: 'choix-txt' }, [h('span', { class: 'choix-nom', texte: x.nom }), h('span', { class: 'choix-detail', texte: x.detail })]),
      h('span', { class: 'coche' + (on ? ' actif' : '') }, on ? icone('coche', 18) : null),
    ]));
  };
  const groupe = (tete, items, vide) => h('section', { class: 'bloc' }, [tete, items.length ? h('ul', { class: 'liste-coches' }, items.map(ligne)) : h('p', { class: 'aide', texte: vide })]);

  const champ = h('input', { type: 'search', class: 'champ', 'aria-label': 'Chercher une équipe, un athlète ou une compétition', placeholder: 'Équipe, athlète, compétition…', maxlength: MAX_SAISIE, autocomplete: 'off', spellcheck: 'false' });
  const zone = h('div', {});
  const etat = h('p', { class: 'aide', 'aria-live': 'polite' });
  const bouton = h('button', { type: 'button', class: 'bouton-plein large', onclick: finir });

  const maj = () => {
    const q = champ.value.slice(0, MAX_SAISIE).trim();
    const n = ctx.prefs.suivis.length;
    bouton.textContent = n ? `C’est parti (${n} favori${n > 1 ? 's' : ''})` : 'Passer pour l’instant';
    if (q.length >= 2) {
      const r = resultats(q);
      etat.textContent = r.length === MAX_RESULTATS ? `Les ${MAX_RESULTATS} premiers résultats.` : `${r.length || 'Aucun'} résultat${r.length > 1 ? 's' : ''}.`;
      zone.replaceChildren(h('ul', { class: 'liste-coches' }, r.map(ligne)));
      return;
    }
    etat.textContent = '';
    const groupes = propositions();
    const proposes = new Set(groupes.flatMap((g) => g.items.map((x) => x.id)));
    const autres = ctx.prefs.suivis.filter((id) => !proposes.has(id) && suiviConnu(id)).map((id) => ({ id, nom: nomSuivi(id), detail: nomLongSport(sportDuSuivi(id)) }));
    const titre = (texte) => h('h2', { class: 'titre-2', texte });
    zone.replaceChildren(...[
      autres.length ? groupe(titre('Déjà choisis'), autres) : null,
      ...groupes.map((g) => (g.proche ? groupe(h('div', { class: 'titre-action' }, [titre(`Près de ${ctx.prefs.villes[0]}`),
        h('button', { type: 'button', class: 'lien-effacer', onclick: changerVille, texte: 'Changer de ville' })]), g.items, 'Pas d’équipe connue près de cette ville. Cherchez-en une ci-dessus.')
        : g.items.length ? groupe(titre(g.titre), g.items) : null)),
    ].filter(Boolean));
  };
  let listesDemandees = false;
  champ.addEventListener('input', () => {
    maj();
    if (listesDemandees || champ.value.trim().length < 2) return;
    listesDemandees = true;   // les listes d'athlètes ne sont téléchargées que si on cherche quelqu'un
    Promise.all(sportsAvecAthletes().map((s) => assurerAthletes(s.id))).then((r) => { if (r.some(Boolean)) maj(); });
  });

  return {
    maj,
    tete: h('div', { class: 'bienvenue-tete' }, [
      h('span', { class: 'marque' }, [h('span', { class: 'logo', 'aria-hidden': 'true', texte: 'JC' }), h('span', { class: 'marque-nom', texte: 'JayClem Sports' })]),
      h('h1', { class: 'titre-1', texte: 'Quelles équipes aimez-vous ?' }),
      h('p', { class: 'fiche-sous', texte: 'Leurs matchs et leurs résultats s’afficheront en premier. Vos choix restent sur ce téléphone.' }),
    ]),
    contenu: h('div', { class: 'bienvenue-corps' }, [
      h('div', { class: 'champ-ligne' }, [icone('loupe', 18), champ]), etat, zone,
      h('div', { class: 'bienvenue-pied' }, bouton),
    ]),
  };
}
