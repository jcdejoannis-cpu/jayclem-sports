// Agenda (premier écran) : ce qui arrive, dans une liste continue, un mois à la fois. « Mes favoris » par défaut, un sport ou tous les sports avec « + ».
import { h, cleMois, nomMois } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir, nomSuivi, jourAffiche } from '../modele.js';
import { listeLignes, ligneEvenement, vide } from '../composants.js';
import { F, boutonAutre, enTete, vueCourante, garder, pourFavori, invitation, enAttente, favoriChoisi, dansMesFavoris, nombreDeMois, lienFicheChoisie, autresFavoris } from './filtres.js';


export function rendre(ctx) {
  const filtres = enTete(ctx, { avecLieu: true });
  const favoris = vueCourante(ctx) === 'favoris';
  const evts = tousLesEvenements().filter((e) => estAVenir(e) && (favoris ? dansMesFavoris(e) : garder(e, { avecLieu: true })));
  const moisDe = (e) => cleMois(jourAffiche(e));
  const mois = [...new Set(evts.map(moisDe))].sort();
  const nbMois = nombreDeMois(evts, mois, moisDe, F.mois.agenda);
  const visibles = new Set(mois.slice(0, nbMois));
  const suivant = mois[nbMois];
  const seul = favoris ? favoriChoisi() : null;
  let contenu;
  if (!favoris && enAttente()) contenu = vide('Chargement de l’agenda…');
  else if (!evts.length) {
    contenu = !favoris ? vide('Aucun événement à venir avec ces filtres.')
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
      prochain ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois.agenda += 1; ctx.rendre(); },
        texte: 'Voir l’agenda ' + (/^[aeiou]/.test(libelle) ? 'd’' : 'de ') + libelle }) : null,
      seul ? lienFicheChoisie() : null,
    ]);
  }
  return { titre: 'Agenda', bouton: boutonAutre(ctx), filtres, contenu };
}
