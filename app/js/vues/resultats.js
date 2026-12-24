// Résultats : ce qui est passé, présenté comme l'Agenda.
//   « Mes favoris » (par défaut) : un petit classement par compétition de mes équipes, puis tous les résultats de mes favoris, du plus récent au plus ancien, un mois à la fois ;
//   un sport ou tous les sports : la dernière journée de chaque compétition, avec un lien vers sa fiche pour tout voir.
import { h, icone, date, cleMois, nomMois } from '../outils.js';
import { ETAT, tousLesEvenements, estResultat, competition, nomSuivi } from '../modele.js';
import { ligneScore, ligneEpreuveResultat, listeLignes, coeur, vide, lienFiche } from '../composants.js';
import { classementsCourts } from './classements.js';
import { F, boutonAutre, enTete, vueCourante, garder, pourFavori, invitation, enAttente, favoriChoisi, dansMesFavoris, nombreDeMois, lienFicheChoisie, autresFavoris } from './filtres.js';

const NB_PAR_COMPETITION = 3;
const JOURS_TOUS = 30;   // « Tous les sports » : les compétitions qui viennent de se jouer ; les autres sont dans leur sport

const ligneResultat = (e, options) => (e.type === 'match' ? ligneScore(e, options) : ligneEpreuveResultat(e, options));

function mesResultats(ctx) {
  const evts = tousLesEvenements().filter((e) => estResultat(e) && dansMesFavoris(e)).reverse();
  const seul = favoriChoisi();
  const classements = classementsCourts(ctx, seul ? [seul] : ctx.prefs.suivis);
  if (!evts.length) return h('div', {}, [classements, vide(!ETAT.parSport.size ? 'Chargement des résultats…' : `Pas de résultat sur les 6 derniers mois : ${seul ? nomSuivi(seul) : 'vos favoris'}.`, lienFicheChoisie())]);
  const moisDe = (e) => cleMois(date(e.debut));
  const mois = [...new Set(evts.map(moisDe))];
  const nbMois = nombreDeMois(evts, mois, moisDe, F.mois.resultats);
  const visibles = new Set(mois.slice(0, nbMois));
  const suivant = evts.find((e) => moisDe(e) === mois[nbMois]);
  const libelle = suivant ? nomMois(date(suivant.debut)) : '';
  const montres = evts.filter((e) => visibles.has(moisDe(e)));
  return h('div', {}, [
    classements,
    classements ? h('h2', { class: 'titre-liste titre-resultats', texte: 'Derniers résultats' }) : null,
    listeLignes(montres, (e) => ligneResultat(e, { pour: pourFavori(e) })),
    autresFavoris(ctx, evts, montres, (e) => ligneResultat(e, { pour: pourFavori(e) }),
      { titre: 'Avant, pour vos autres favoris', sans: 'Pas de résultat publié sur les 6 derniers mois' }),
    suivant ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { F.mois.resultats += 1; ctx.rendre(); },
      texte: 'Voir les résultats ' + (/^[aeiou]/.test(libelle) ? 'd’' : 'de ') + libelle }) : null,
    lienFicheChoisie(),
  ]);
}

function parCompetition() {
  if (enAttente()) return vide('Chargement des résultats…');
  const lus = tousLesEvenements().filter((e) => estResultat(e) && garder(e, { avecLieu: false })).reverse();
  const recents = F.sport === 'tous' ? lus.filter((e) => ETAT.maintenant - date(e.debut) < JOURS_TOUS * 864e5) : lus;
  const res = recents.length ? recents : lus;   // hors saison : les derniers connus
  const parComp = new Map();
  for (const e of res) {
    if (!parComp.has(e.competition_id)) parComp.set(e.competition_id, []);
    parComp.get(e.competition_id).push(e);
  }
  if (!parComp.size) return vide('Aucun résultat sur les 6 derniers mois avec ces filtres.');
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
      h('div', { class: 'tete-competition' }, [h('h3', { class: 'titre-liste' }, h('a', { href: lienFiche('competition', id), texte: nom })), coeur('comp:' + id, nom)]),
      h('ul', { class: 'lignes' }, montres.map((e) => ligneResultat(e))),
      h('a', { href: lienFiche('competition', id), class: 'lien-suite' },
        [journee.length > montres.length ? `Voir les ${journee.length - montres.length} autres et tous les résultats` : c && c.classement ? 'Tous les résultats et le classement' : 'Tous les résultats', icone('suite', 16)]),
    ]);
  }));
}

export function rendre(ctx) {
  const filtres = enTete(ctx, { avecLieu: false });
  if (vueCourante(ctx) === 'favoris') return { titre: 'Résultats', bouton: boutonAutre(ctx), filtres, contenu: mesResultats(ctx) };
  return { titre: 'Résultats', bouton: boutonAutre(ctx), filtres, contenu: h('div', {}, [
    invitation(ctx),
    h('p', { class: 'aide marge', texte: `La dernière journée de chaque compétition${F.sport === 'tous' ? ' du mois' : ''}. Touchez une compétition pour tout voir.` }),
    parCompetition(),
  ]) };
}
