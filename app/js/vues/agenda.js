// Agenda : tout le calendrier à venir de mes sports, par journée, un mois à la fois.
import { h, date, cleMois, nomMois } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir } from '../modele.js';
import { parJours, vide } from '../composants.js';
import { barreFiltres, garder } from './filtres.js';

const F = { sport: 'tous', genre: 'tous', lieu: 'tous', mois: 1, amateurs: false };

export function rendre(ctx) {
  const filtres = barreFiltres(ctx, F, { avecLieu: true });
  const evts = tousLesEvenements().filter((e) => estAVenir(e) && garder(e, F, { avecLieu: true }));
  const mois = [...new Set(evts.map((e) => cleMois(date(e.debut))))];
  const visibles = new Set(mois.slice(0, F.mois));
  const montres = evts.filter((e) => visibles.has(cleMois(date(e.debut))));
  const suivant = mois[F.mois];
  let contenu;
  if (!evts.length) {
    contenu = vide(ETAT.parSport.size ? 'Aucun événement à venir avec ces filtres.' : 'Chargement de l’agenda…');
  } else {
    const prochain = suivant ? evts.find((e) => cleMois(date(e.debut)) === suivant) : null;
    const libelle = prochain ? nomMois(date(prochain.debut)) : '';
    contenu = h('div', {}, [
      ...parJours(montres),
      prochain ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois += 1; ctx.rendre(); },
        texte: 'Voir l’agenda ' + (/^[aeiou]/.test(libelle) ? 'd’' : 'de ') + libelle }) : null,
    ]);
  }
  return { titre: 'Agenda', filtres, contenu };
}
