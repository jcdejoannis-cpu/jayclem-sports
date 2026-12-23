// Agenda : ce qui arrive, par journée, un mois à la fois. « Mes favoris » par défaut, « Tout » pour le reste (avec filtres).
import { h, cleMois, nomMois } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir, suivisDe, jourAffiche } from '../modele.js';
import { parJours, ligneEvenement, vide } from '../composants.js';
import { enTeteFavoris, vueCourante, garder, nouveauxFiltres, pourFavori, sansFavori } from './filtres.js';

const F = nouveauxFiltres();

export function rendre(ctx) {
  const filtres = enTeteFavoris(ctx, F, { avecLieu: true });
  const favoris = vueCourante(ctx, F) === 'favoris';
  if (favoris && !ctx.prefs.suivis.length) return { titre: 'Agenda', filtres, contenu: sansFavori(ctx, F) };
  const evts = tousLesEvenements().filter((e) => estAVenir(e) && (favoris ? suivisDe(e).length : garder(e, F, { avecLieu: true })));
  const moisDe = (e) => cleMois(jourAffiche(e));
  const mois = [...new Set(evts.map(moisDe))].sort();
  const visibles = new Set(mois.slice(0, F.mois));
  const suivant = mois[F.mois];
  let contenu;
  if (!evts.length) {
    contenu = vide(!ETAT.parSport.size ? 'Chargement de l’agenda…' : favoris ? 'Pas encore de date publiée pour vos favoris.' : 'Aucun événement à venir avec ces filtres.');
  } else {
    const prochain = suivant ? evts.find((e) => moisDe(e) === suivant) : null;
    const libelle = prochain ? nomMois(jourAffiche(prochain)) : '';
    contenu = h('div', {}, [
      ...parJours(evts.filter((e) => visibles.has(moisDe(e))), (e) => ligneEvenement(e, favoris ? { pour: pourFavori(e), sport: true } : {})),
      prochain ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois += 1; ctx.rendre(); },
        texte: 'Voir l’agenda ' + (/^[aeiou]/.test(libelle) ? 'd’' : 'de ') + libelle }) : null,
    ]);
  }
  return { titre: 'Agenda', filtres, contenu };
}
