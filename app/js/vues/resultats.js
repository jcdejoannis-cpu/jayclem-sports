// Résultats : forme de mes suivis (3 derniers matchs ou courses), puis 6 mois de résultats par mois.
import { h, date, cleMois, titreMois } from '../outils.js';
import { ETAT, tousLesEvenements, estResultat, estEdf, partiesEdf, analyseEquipe, analyseAthlete, athleteParId, equipeParId, nomSuivi, estEquipe } from '../modele.js';
import { ligneScore, ligneEpreuveResultat, tuilesForme, tuilesPlaces, titre2, vide, lienFiche } from '../composants.js';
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
    cartes.push(h('li', { class: 'carte-forme' }, [
      h('div', { class: 'carte-forme-tete' }, [h('a', { href: fiche, class: 'carte-forme-nom', texte: nom }), tuiles]),
      h('p', { class: 'carte-forme-phrase', texte: a.phrase }),
    ]));
  }
  return cartes;
}

export function rendre(ctx) {
  const filtres = barreFiltres(ctx, F, { avecLieu: false });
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
