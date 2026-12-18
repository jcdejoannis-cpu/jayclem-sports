// Résultats : forme de mes suivis (3 derniers matchs ou courses), puis 6 mois de résultats par mois.
import { h, date, cleMois, titreMois } from '../outils.js';
import { ETAT, tousLesEvenements, estResultat, estAVenir, estEdf, partiesEdf, analyseEquipe, analyseAthlete, athleteParId, equipeParId, nomSuivi, estEquipe, concerne, nomSport, competition } from '../modele.js';
import { ligneScore, ligneEpreuveResultat, ligneEvenement, tuilesForme, tuilesPlaces, titre2, vide, lienFiche } from '../composants.js';
import { barreFiltres, garder } from './filtres.js';

const F = { sport: 'tous', genre: 'tous', lieu: 'tous', mois: 1 };

/** Cartes « forme » pour les équipes et athlètes suivis (filtrées par sport). */
export function cartesForme(suivis, filtreSport = 'tous') {
  const cartes = [];
  for (const id of suivis) {
    let a = null;
    let nom = nomSuivi(id);
    let sportId;
    let tuiles;
    let fiche;
    if (estEdf(id)) {
      const { sport, g } = partiesEdf(id);
      sportId = sport;
      if (!estEquipe(sport)) continue;
      a = analyseEquipe(sport, 'France', g === 'f' ? 'femmes' : 'hommes');
      if (a) tuiles = tuilesForme(a.forme);
      fiche = lienFiche('equipe', id);
    } else if (id.startsWith('comp:')) continue;
    else {
      const eq = equipeParId(id);
      const at = !eq && athleteParId(id);
      sportId = id.split(':')[0];
      if (eq) { a = analyseEquipe(eq.sport, eq.nom); nom = eq.nom; if (a) tuiles = tuilesForme(a.forme); fiche = lienFiche('equipe', id); }
      if (at) { a = analyseAthlete(id); nom = at.nom; if (a) tuiles = tuilesPlaces(a.rangs); fiche = lienFiche('athlete', id); }
    }
    if (!a || (filtreSport !== 'tous' && sportId !== filtreSport)) continue;
    cartes.push(h('li', { class: 'carte-forme', 'data-id': id }, [
      h('div', { class: 'carte-forme-tete' }, [h('a', { href: fiche, class: 'carte-forme-nom', texte: nom }), tuiles]),
      h('p', { class: 'carte-forme-phrase', texte: a.phrase }),
    ]));
  }
  return cartes;
}

const NB_A_VENIR = 3;
const NB_RESULTATS = 5;

/** Lien vers la fiche d'un suivi (équipe, équipe de France, athlète, compétition). */
function ficheDuSuivi(id) {
  if (id.startsWith('comp:')) return lienFiche('competition', id.slice(5));
  if (estEdf(id) || equipeParId(id)) return lienFiche('equipe', id);
  return lienFiche('athlete', id);
}

function sportDuSuivi(id) {
  if (estEdf(id)) return partiesEdf(id).sport;
  if (id.startsWith('comp:')) return (competition(id.slice(5)) || {}).sport;
  return id.split(':')[0];
}

/** Vue « Favoris » : pour chaque suivi, la forme, les prochains rendez-vous et les derniers résultats. */
function vueFavoris(ctx) {
  const suivis = ctx.prefs.suivis;
  if (!suivis.length) {
    return vide('Ajoutez des équipes, des clubs ou des athlètes dans Mes suivis pour voir ici leurs résultats et leurs prochains matchs.',
      h('a', { href: '#suivis', class: 'bouton-plein', texte: 'Aller dans Mes suivis' }));
  }
  if (!ETAT.parSport.size) return vide('Chargement des résultats…');
  const tous = tousLesEvenements();
  const forme = new Map(cartesForme(suivis).map((c) => [c.dataset.id, c]));
  return h('div', {}, suivis.map((id) => {
    const evts = tous.filter((e) => concerne(id, e) && (F.genre === 'tous' || e.genre === F.genre || e.genre === 'mixte'));
    const prochains = evts.filter(estAVenir).slice(0, NB_A_VENIR);
    const resultats = evts.filter(estResultat).reverse().slice(0, NB_RESULTATS);
    const sportId = sportDuSuivi(id);
    const carte = forme.get(id);
    return h('section', { class: 'bloc bloc-favori', 'aria-label': nomSuivi(id) }, [
      h('div', { class: 'titre-ligne' }, [
        h('h2', { class: 'titre-2' }, h('a', { href: ficheDuSuivi(id), class: 'lien-favori', texte: nomSuivi(id) })),
        h('span', { class: 'favori-sport', texte: sportId ? nomSport(sportId) : '' }),
      ]),
      carte ? h('div', { class: 'favori-forme' }, [carte.querySelector('.carte-forme-tete').lastChild, carte.querySelector('.carte-forme-phrase')]) : null,
      h('h3', { class: 'sous-titre', texte: 'À venir' }),
      prochains.length ? h('ul', { class: 'lignes' }, prochains.map((e) => ligneEvenement(e, { caseJour: true })))
        : h('p', { class: 'aide', texte: 'Rien de prévu pour l’instant.' }),
      h('h3', { class: 'sous-titre', texte: 'Derniers résultats' }),
      resultats.length ? h('ul', { class: 'lignes' }, resultats.map((e) => (e.type === 'match' ? ligneScore(e) : ligneEpreuveResultat(e))))
        : h('p', { class: 'aide', texte: 'Pas de résultat sur les 6 derniers mois.' }),
      h('a', { href: ficheDuSuivi(id), class: 'lien-tout-voir', texte: 'Tout voir' }),
    ]);
  }));
}

export function rendre(ctx) {
  const filtres = barreFiltres(ctx, F, { avecLieu: false, avecFavoris: true });
  if (F.sport === 'favoris') return { titre: 'Résultats', filtres, contenu: vueFavoris(ctx) };
  const res = tousLesEvenements().filter((e) => estResultat(e) && garder(e, F, { avecLieu: false })).reverse();
  const cartes = cartesForme(ctx.prefs.suivis, F.sport);
  const mois = [...new Set(res.map((e) => cleMois(date(e.debut))))];
  const blocs = mois.slice(0, F.mois + 1).map((m) => {
    const lot = res.filter((e) => cleMois(date(e.debut)) === m);
    return h('section', { class: 'jour' }, [
      h('h3', { class: 'bandeau', texte: titreMois(date(lot[0].debut)) }),
      h('ul', { class: 'lignes' }, lot.map((e) => (e.type === 'match' ? ligneScore(e) : ligneEpreuveResultat(e)))),
    ]);
  });
  const contenu = h('div', {}, [
    cartes.length ? h('section', { class: 'bloc' }, [titre2('Forme de mes suivis'), h('ul', { class: 'cartes-forme' }, cartes)]) : null,
    res.length ? blocs : vide(ETAT.parSport.size ? 'Aucun résultat sur les 6 derniers mois avec ces filtres.' : 'Chargement des résultats…'),
    mois.length > F.mois + 1 ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois += 1; ctx.rendre(); }, texte: 'Voir le mois précédent' }) : null,
  ]);
  return { titre: 'Résultats', filtres, contenu };
}
