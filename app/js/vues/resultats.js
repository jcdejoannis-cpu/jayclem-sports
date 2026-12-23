// Résultats : ce qui est passé, présenté comme l'Agenda.
//   « Mes favoris » (par défaut) : tous les résultats de mes favoris, par journée, un mois à la fois ;
//   « Tout » : la dernière journée de chaque compétition, avec un lien vers sa fiche pour tout voir.
import { h, icone, date, jourCourt, cleMois, nomMois } from '../outils.js';
import { ETAT, tousLesEvenements, estResultat, competition, nomSuivi } from '../modele.js';
import { ligneScore, ligneEpreuveResultat, parJours, coeur, vide, lienFiche } from '../composants.js';
import { enTeteFavoris, vueCourante, garder, nouveauxFiltres, pourFavori, sansFavori, favoriChoisi, dansMesFavoris, nombreDeMois, lienFicheChoisie, autresFavoris } from './filtres.js';

const F = nouveauxFiltres();
const NB_PAR_COMPETITION = 3;

const ligneResultat = (e, options) => (e.type === 'match' ? ligneScore(e, options) : ligneEpreuveResultat(e, options));

function mesResultats(ctx) {
  const evts = tousLesEvenements().filter((e) => estResultat(e) && dansMesFavoris(e)).reverse();
  const seul = favoriChoisi();
  if (!evts.length) return vide(!ETAT.parSport.size ? 'Chargement des résultats…' : `Pas de résultat sur les 6 derniers mois : ${seul ? nomSuivi(seul) : 'vos favoris'}.`, lienFicheChoisie());
  const moisDe = (e) => cleMois(date(e.debut));
  const mois = [...new Set(evts.map(moisDe))];
  const nbMois = nombreDeMois(evts, mois, moisDe, F);
  const visibles = new Set(mois.slice(0, nbMois));
  const suivant = evts.find((e) => moisDe(e) === mois[nbMois]);
  const libelle = suivant ? nomMois(date(suivant.debut)) : '';
  const montres = evts.filter((e) => visibles.has(moisDe(e)));
  return h('div', {}, [
    ...parJours(montres, (e) => ligneResultat(e, { sansJour: true, pour: pourFavori(e) })),
    autresFavoris(ctx, evts, montres, (e) => ligneResultat(e, { pour: pourFavori(e) }),
      { titre: 'Avant, pour vos autres favoris', sans: 'Pas de résultat publié sur les 6 derniers mois' }),
    suivant ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois += 1; ctx.rendre(); },
      texte: 'Voir les résultats ' + (/^[aeiou]/.test(libelle) ? 'd’' : 'de ') + libelle }) : null,
    lienFicheChoisie(),
  ]);
}

function parCompetition() {
  const res = tousLesEvenements().filter((e) => estResultat(e) && garder(e, F, { avecLieu: false })).reverse();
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
    const nom = (c && c.nom) || lot[0].competition;
    return h('section', { class: 'jour bloc-competition' }, [
      h('div', { class: 'bandeau' }, [h('h3', { class: 'bandeau-titre' }, h('a', { href: lienFiche('competition', id), class: 'bandeau-lien', texte: nom })),
        h('span', { class: 'etiquette', texte: jourCourt(date(lot[0].debut), ETAT.maintenant) }), coeur('comp:' + id, nom)]),
      h('ul', { class: 'lignes' }, montres.map((e) => ligneResultat(e))),
      h('a', { href: lienFiche('competition', id), class: 'lien-suite' },
        [journee.length > montres.length ? `Voir les ${journee.length - montres.length} autres et tous les résultats` : 'Tous les résultats et le classement', icone('suite', 16)]),
    ]);
  }));
}

export function rendre(ctx) {
  const filtres = enTeteFavoris(ctx, F, { avecLieu: false });
  if (vueCourante(ctx, F) === 'favoris') return { titre: 'Résultats', filtres, contenu: ctx.prefs.suivis.length ? mesResultats(ctx) : sansFavori(ctx, F) };
  return { titre: 'Résultats', filtres, contenu: h('div', {}, [
    h('p', { class: 'aide marge', texte: 'La dernière journée de chaque compétition. Touchez une compétition pour tout voir.' }),
    parCompetition(),
  ]) };
}
