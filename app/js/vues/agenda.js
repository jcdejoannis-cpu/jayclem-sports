// Agenda (premier écran) : ce qui arrive, dans une liste continue, un mois à la fois. « Mes favoris » par défaut, « Tout » pour le reste (avec filtres).
import { h, cleMois, nomMois } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir, nomSuivi, jourAffiche } from '../modele.js';
import { listeLignes, ligneEvenement, vide } from '../composants.js';
import { enTeteFavoris, vueCourante, garder, nouveauxFiltres, pourFavori, invitation, rienDansTout, favoriChoisi, dansMesFavoris, nombreDeMois, lienFicheChoisie, autresFavoris } from './filtres.js';

const F = nouveauxFiltres();

export function rendre(ctx) {
  const filtres = enTeteFavoris(ctx, F, { avecLieu: true });
  const favoris = vueCourante(ctx, F) === 'favoris';
  const evts = tousLesEvenements().filter((e) => estAVenir(e) && (favoris ? dansMesFavoris(e) : garder(e, F, { avecLieu: true })));
  const moisDe = (e) => cleMois(jourAffiche(e));
  const mois = [...new Set(evts.map(moisDe))].sort();
  const nbMois = nombreDeMois(evts, mois, moisDe, F);
  const visibles = new Set(mois.slice(0, nbMois));
  const suivant = mois[nbMois];
  const seul = favoris ? favoriChoisi() : null;
  let contenu;
  if (!evts.length) {
    contenu = !favoris ? rienDansTout(ctx, ETAT.parSport.size ? 'Aucun événement à venir avec ces filtres.' : 'Chargement de l’agenda…')
      : vide(!ETAT.parSport.size ? 'Chargement de l’agenda…' : seul ? `Pas de date à venir publiée : ${nomSuivi(seul)}.`
        : 'Pas encore de date publiée pour vos favoris.', seul ? lienFicheChoisie() : null);
  } else {
    const prochain = suivant ? evts.find((e) => moisDe(e) === suivant) : null;
    const libelle = prochain ? nomMois(jourAffiche(prochain)) : '';
    const montres = evts.filter((e) => visibles.has(moisDe(e)));
    contenu = h('div', {}, [
      invitation(ctx),
      listeLignes(montres, (e) => ligneEvenement(e, { pour: favoris ? pourFavori(e) : null })),
      favoris ? autresFavoris(ctx, evts, montres, (e) => ligneEvenement(e, { pour: pourFavori(e) }),
        { titre: 'Plus tard, pour vos autres favoris', sans: 'Pas encore de date publiée' }) : null,
      prochain ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois += 1; ctx.rendre(); },
        texte: 'Voir l’agenda ' + (/^[aeiou]/.test(libelle) ? 'd’' : 'de ') + libelle }) : null,
      seul ? lienFicheChoisie() : null,
    ]);
  }
  return { titre: 'Agenda', filtres, contenu };
}
