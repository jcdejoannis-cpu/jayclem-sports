// Agenda : ce qui arrive, par journée, un mois à la fois. « Mes favoris » par défaut, « Tout » pour le reste (avec filtres).
import { h, cleMois, nomMois } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir, nomSuivi, jourAffiche } from '../modele.js';
import { parJours, ligneEvenement, vide } from '../composants.js';
import { enTeteFavoris, vueCourante, garder, nouveauxFiltres, pourFavori, sansFavori, favoriChoisi, dansMesFavoris, nombreDeMois, lienFicheChoisie, autresFavoris } from './filtres.js';

const F = nouveauxFiltres();

export function rendre(ctx) {
  const filtres = enTeteFavoris(ctx, F, { avecLieu: true });
  const favoris = vueCourante(ctx, F) === 'favoris';
  if (favoris && !ctx.prefs.suivis.length) return { titre: 'Agenda', filtres, contenu: sansFavori(ctx, F) };
  const evts = tousLesEvenements().filter((e) => estAVenir(e) && (favoris ? dansMesFavoris(e) : garder(e, F, { avecLieu: true })));
  const moisDe = (e) => cleMois(jourAffiche(e));
  const mois = [...new Set(evts.map(moisDe))].sort();
  const nbMois = favoris ? nombreDeMois(evts, mois, moisDe, F) : F.mois;
  const visibles = new Set(mois.slice(0, nbMois));
  const suivant = mois[nbMois];
  const seul = favoris ? favoriChoisi() : null;
  let contenu;
  if (!evts.length) {
    contenu = vide(!ETAT.parSport.size ? 'Chargement de l’agenda…' : seul ? `Pas de date à venir publiée : ${nomSuivi(seul)}.`
      : favoris ? 'Pas encore de date publiée pour vos favoris.' : 'Aucun événement à venir avec ces filtres.', seul ? lienFicheChoisie() : null);
  } else {
    const prochain = suivant ? evts.find((e) => moisDe(e) === suivant) : null;
    const libelle = prochain ? nomMois(jourAffiche(prochain)) : '';
    const montres = evts.filter((e) => visibles.has(moisDe(e)));
    contenu = h('div', {}, [
      ...parJours(montres, (e) => ligneEvenement(e, favoris ? { pour: pourFavori(e), sport: true } : {})),
      favoris ? autresFavoris(ctx, evts, montres, (e) => ligneEvenement(e, { pour: pourFavori(e), sport: true, caseJour: true }),
        { titre: 'Plus tard, pour vos autres favoris', sans: 'Pas encore de date publiée' }) : null,
      prochain ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois += 1; ctx.rendre(); },
        texte: 'Voir l’agenda ' + (/^[aeiou]/.test(libelle) ? 'd’' : 'de ') + libelle }) : null,
      seul ? lienFicheChoisie() : null,
    ]);
  }
  return { titre: 'Agenda', filtres, contenu };
}
