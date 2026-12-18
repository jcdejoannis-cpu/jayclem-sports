// Résultats.
//   « Favoris » (par défaut quand on suit quelque chose) : une rangée de tous mes favoris, cliquables.
//     « Tous » = un résumé par favori (forme, dernier résultat, prochain rendez-vous) ;
//     un favori = son détail (forme, à venir, tous ses derniers résultats). Adresse partageable : #favori-<id>.
//   « Tous » ou un sport : la dernière journée de chaque compétition (amateurs : seulement les clubs près de chez moi),
//     avec un lien vers la fiche de la compétition pour tout voir.
import { h, icone, date, jourCourt } from '../outils.js';
import { ETAT, tousLesEvenements, estResultat, estAVenir, estEdf, partiesEdf, analyseEquipe, analyseAthlete, athleteParId, equipeParId,
  nomSuivi, estEquipe, concerne, nomSport, competition, personnes, idAthlete, rang, procheDeMesVilles, noteAncienne } from '../modele.js';
import { ligneScore, ligneEpreuveResultat, ligneEvenement, tuilesForme, tuilesPlaces, titre2, vide, lienFiche } from '../composants.js';
import { barreFiltres, garder } from './filtres.js';

const F = { sport: null, genre: 'tous', lieu: 'tous', mois: 1, favori: null, nbResultats: 10 };
const NB_A_VENIR = 5;
const NB_PAR_COMPETITION = 6;
const NB_RESUMES_ACCUEIL = 6;

/** Ouvre la vue d'un favori (route #favori-<id>, ou « tous » pour le résumé de tous mes favoris). */
export function choisirFavori(id) {
  F.sport = 'favoris';
  F.favori = id === 'tous' ? null : id;
  F.nbResultats = 10;
}

// ---------------------------------------------------------------- un favori : ce qu'on sait de lui
function sportDuSuivi(id) {
  if (estEdf(id)) return partiesEdf(id).sport;
  if (id.startsWith('comp:')) return (competition(id.slice(5)) || {}).sport;
  return id.split(':')[0];
}

function ficheDuSuivi(id) {
  if (id.startsWith('comp:')) return lienFiche('competition', id.slice(5));
  if (estEdf(id) || equipeParId(id)) return lienFiche('equipe', id);
  return lienFiche('athlete', id);
}

/** Forme d'un favori : tuiles (V/N/D ou places) et phrase, ou null (compétition, équipe de France d'un sport individuel). */
function formeDe(id) {
  if (id.startsWith('comp:')) return null;
  if (estEdf(id)) {
    const { sport, g } = partiesEdf(id);
    const a = estEquipe(sport) ? analyseEquipe(sport, 'France', g === 'f' ? 'femmes' : 'hommes') : null;
    return a ? { tuiles: tuilesForme(a.forme), phrase: a.phrase } : null;
  }
  const eq = equipeParId(id);
  if (eq) {
    const a = analyseEquipe(eq.sport, eq.nom, eq.genre);
    return a ? { tuiles: tuilesForme(a.forme), phrase: a.phrase } : null;
  }
  const a = athleteParId(id) ? analyseAthlete(id) : null;
  return a ? { tuiles: tuilesPlaces(a.rangs), phrase: a.phrase } : null;
}

const garderGenre = (e) => F.genre === 'tous' || e.genre === F.genre || e.genre === 'mixte';

/** Une phrase courte pour un résultat, vu depuis ce favori : « 34–26 contre Narbonne », « 11e », « Français : 2e X ». */
function texteResultat(id, e) {
  if (e.type === 'match') return `${e.domicile} ${e.score_domicile}–${e.score_exterieur} ${e.exterieur}`;
  const r = e.resultat || {};
  if (!estEdf(id) && !id.startsWith('comp:')) {
    const p = personnes(e).find((x) => idAthlete(e.sport, x.nom) === id);
    if (p) return `${rang(p.rang)} · ${e.nom}`;
  }
  if (estEdf(id) && (r.francais || []).length) return `${e.nom} · meilleur Français : ${rang(r.francais[0].rang)} ${r.francais[0].nom}`;
  if ((r.podium || []).length) return `${e.nom} · 1er ${r.podium[0].nom}`;
  return e.nom;
}

function texteProchain(e) {
  return e.type === 'match' ? `${e.domicile} – ${e.exterieur}` : [e.nom, e.ville].filter(Boolean).join(', ');
}

/** Résumé d'un favori sur une ligne cliquable (Accueil et Résultats) : forme, dernier résultat, prochain rendez-vous. */
export function resumeFavori(id, { lien } = {}) {
  const evts = tousLesEvenements().filter((e) => concerne(id, e) && garderGenre(e));
  const dernier = evts.filter(estResultat).pop();
  const prochain = evts.find(estAVenir);
  const forme = formeDe(id);
  const sportId = sportDuSuivi(id);
  const ancienne = dernier ? noteAncienne(dernier) : null;
  return h('li', { class: 'resume-favori' }, h('a', { href: lien || '#favori-' + encodeURIComponent(id), class: 'resume-lien' }, [
    h('div', { class: 'resume-tete' }, [
      h('span', { class: 'resume-nom' }, [sportId ? icone(sportId, 18) : null, h('span', { texte: nomSuivi(id) })]),
      forme ? forme.tuiles : null,
    ]),
    dernier ? h('p', { class: 'resume-ligne' }, [h('span', { class: 'resume-quand', texte: jourCourt(date(dernier.debut), ETAT.maintenant) }), texteResultat(id, dernier)])
      : h('p', { class: 'resume-ligne aide', texte: 'Pas de résultat sur les 6 derniers mois.' }),
    ancienne ? h('p', { class: 'resume-ancien', texte: ancienne }) : null,
    prochain ? h('p', { class: 'resume-ligne resume-prochain' }, [h('span', { class: 'resume-quand', texte: 'Prochain : ' + jourCourt(date(prochain.debut), ETAT.maintenant) }), texteProchain(prochain)])
      : h('p', { class: 'resume-ligne aide', texte: 'Pas de date à venir publiée.' }),
    h('span', { class: 'resume-fleche', 'aria-hidden': 'true' }, icone('suite', 18)),
  ]));
}

/** Les résumés de mes favoris (pour l'Accueil). */
export function resumesFavoris(suivis, max = NB_RESUMES_ACCUEIL) {
  return suivis.slice(0, max).map((id) => resumeFavori(id));
}

// ---------------------------------------------------------------- vue « Favoris »
function rangeeFavoris(suivis) {
  const lien = (id, texte, actif, sportId) => h('a', {
    href: '#favori-' + encodeURIComponent(id), class: 'puce puce-favori' + (actif ? ' actif' : ''), 'aria-current': actif ? 'true' : null,
  }, [sportId ? icone(sportId, 16) : icone('favoris', 16), h('span', { texte })]);
  return h('nav', { class: 'rangee-favoris', 'aria-label': 'Mes favoris' }, [
    lien('tous', 'Tous mes favoris', !F.favori),
    ...suivis.map((id) => lien(id, nomSuivi(id), F.favori === id, sportDuSuivi(id))),
  ]);
}

function detailFavori(ctx, id) {
  const evts = tousLesEvenements().filter((e) => concerne(id, e) && garderGenre(e));
  const prochains = evts.filter(estAVenir).slice(0, NB_A_VENIR);
  const resultats = evts.filter(estResultat).reverse();
  const forme = formeDe(id);
  const sportId = sportDuSuivi(id);
  const ancienne = resultats.length ? noteAncienne(resultats[0]) : null;
  const comps = [...new Set(evts.map((e) => e.competition_id))].map(competition).filter((c) => c && c.classement);
  return h('section', { class: 'detail-favori', 'aria-label': nomSuivi(id) }, [
    h('div', { class: 'titre-ligne' }, [
      h('h2', { class: 'titre-2', texte: nomSuivi(id) }),
      h('span', { class: 'favori-sport', texte: sportId ? nomSport(sportId) : '' }),
    ]),
    forme ? h('div', { class: 'carte-forme' }, [h('div', { class: 'carte-forme-tete' }, [h('span', { class: 'titre-3', texte: 'Forme' }), forme.tuiles]),
      h('p', { class: 'carte-forme-phrase', texte: forme.phrase })]) : null,
    ancienne ? h('p', { class: 'resume-ancien', texte: ancienne + ' La source n’a rien publié depuis.' }) : null,
    h('h3', { class: 'sous-titre', texte: 'À venir' }),
    prochains.length ? h('ul', { class: 'lignes' }, prochains.map((e) => ligneEvenement(e, { caseJour: true })))
      : h('p', { class: 'aide', texte: 'Pas de date à venir publiée.' }),
    h('h3', { class: 'sous-titre', texte: `Derniers résultats${resultats.length ? ` (${resultats.length})` : ''}` }),
    resultats.length ? h('ul', { class: 'lignes' }, resultats.slice(0, F.nbResultats).map((e) => (e.type === 'match' ? ligneScore(e) : ligneEpreuveResultat(e))))
      : h('p', { class: 'aide', texte: 'Pas de résultat sur les 6 derniers mois.' }),
    resultats.length > F.nbResultats ? h('button', { type: 'button', class: 'bouton-plus', texte: 'Voir plus de résultats',
      onclick: () => { F.nbResultats += 10; ctx.rendre(); } }) : null,
    h('div', { class: 'liens-favori' }, [
      h('a', { href: ficheDuSuivi(id), class: 'lien-suite' }, ['Fiche complète', icone('suite', 16)]),
      ...comps.map((c) => h('a', { href: lienFiche('competition', c.id), class: 'lien-suite' }, [`Classement : ${c.nom}`, icone('suite', 16)])),
    ]),
  ]);
}

function vueFavoris(ctx) {
  const suivis = ctx.prefs.suivis;
  if (!suivis.length) {
    return vide('Ajoutez des équipes, des clubs ou des athlètes dans Mes suivis pour voir ici leurs résultats et leurs prochains matchs.',
      h('a', { href: '#suivis', class: 'bouton-plein', texte: 'Aller dans Mes suivis' }));
  }
  if (F.favori && !suivis.includes(F.favori)) F.favori = null;
  if (!ETAT.parSport.size) return h('div', {}, [rangeeFavoris(suivis), vide('Chargement des résultats…')]);
  return h('div', {}, [
    rangeeFavoris(suivis),
    F.favori ? detailFavori(ctx, F.favori)
      : h('section', { class: 'bloc' }, [
        h('p', { class: 'aide', texte: 'Touchez un favori pour voir tous ses résultats et ses prochains rendez-vous.' }),
        h('ul', { class: 'resumes' }, suivis.map((id) => resumeFavori(id))),
      ]),
  ]);
}

// ---------------------------------------------------------------- vue « Tous » ou un sport
/** Match amateur : gardé seulement si un des deux clubs est près de chez moi (ou suivi). */
function amateurUtile(e) {
  if (e.type !== 'match' || e.niveau !== 'amateur') return true;
  if (ETAT.prefs.suivis.some((id) => concerne(id, e))) return true;
  return Boolean(procheDeMesVilles(e.ville_domicile) || procheDeMesVilles(e.ville_exterieur));
}

function vueParCompetition() {
  const res = tousLesEvenements().filter((e) => estResultat(e) && garder(e, F, { avecLieu: false }) && amateurUtile(e)).reverse();
  const parComp = new Map();
  for (const e of res) {
    if (!parComp.has(e.competition_id)) parComp.set(e.competition_id, []);
    parComp.get(e.competition_id).push(e);
  }
  if (!parComp.size) return vide(ETAT.parSport.size ? 'Aucun résultat sur les 6 derniers mois avec ces filtres.' : 'Chargement des résultats…');
  const suivies = (id) => ETAT.prefs.suivis.includes('comp:' + id);
  const blocs = [...parComp.entries()].sort((a, b) => (suivies(b[0]) - suivies(a[0])) || (a[1][0].debut < b[1][0].debut ? 1 : -1));
  return h('div', {}, blocs.map(([id, lot]) => {
    // La dernière journée : les résultats des 4 jours qui précèdent le plus récent.
    const fin = date(lot[0].debut).getTime();
    const journee = lot.filter((e) => fin - date(e.debut).getTime() <= 4 * 864e5);
    const montres = journee.slice(0, NB_PAR_COMPETITION);
    const c = competition(id);
    return h('section', { class: 'jour bloc-competition' }, [
      h('h3', { class: 'bandeau' }, [h('a', { href: lienFiche('competition', id), class: 'bandeau-lien', texte: (c && c.nom) || lot[0].competition }),
        h('span', { class: 'etiquette', texte: jourCourt(date(lot[0].debut), ETAT.maintenant) })]),
      h('ul', { class: 'lignes' }, montres.map((e) => (e.type === 'match' ? ligneScore(e) : ligneEpreuveResultat(e)))),
      h('a', { href: lienFiche('competition', id), class: 'lien-suite' },
        [journee.length > montres.length ? `Voir les ${journee.length - montres.length} autres et tous les résultats` : 'Tous les résultats et le classement', icone('suite', 16)]),
    ]);
  }));
}

export function rendre(ctx) {
  if (F.sport === null) F.sport = ctx.prefs.suivis.length ? 'favoris' : 'tous';  // première ouverture : mes favoris d'abord
  const filtres = barreFiltres(ctx, F, { avecLieu: false, avecFavoris: true });
  if (F.sport === 'favoris') return { titre: 'Résultats', filtres, contenu: vueFavoris(ctx) };
  return { titre: 'Résultats', filtres, contenu: h('div', {}, [
    h('p', { class: 'aide marge', texte: 'La dernière journée de chaque compétition. Touchez une compétition pour tout voir.' }),
    vueParCompetition(),
  ]) };
}
