// « Mon programme » : seulement les matchs et les courses choisis avec « À voir », dans l'ordre des dates, avec leurs chaînes.
// La liste est sur le téléphone (prefs.programme : identifiant, sport, dates et nom) ; le reste vient des données publiées.
import { h, icone, date, cleJour } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir, estResultat, nomEvenement } from '../modele.js';
import { ACTIONS, ligneEvenement, ligneScore, ligneEpreuveResultat, caseEvenement, nomDuSport, lienAgenda, titre2, vide } from '../composants.js';
import { choixProgramme } from '../preferences.js';

const JOURS_APRES = 7;   // un événement passé reste une semaine, avec son résultat

/** Le ou les événements publiés pour un choix. L'identifiant peut changer (autre source, ou course publiée ensuite par catégorie :
 *  « Manche 5 – Koksijde » devient « Manche 5 – Koksijde · Élite hommes ») : on retrouve alors le même nom, aux mêmes dates. */
function retrouver(c, tous) {
  const exact = tous.find((e) => e.id === c.id);
  if (exact) return [exact];
  const [debut, fin] = [cleJour(date(c.date)), cleJour(date(c.fin))];
  return tous.filter((e) => {
    if (e.sport !== c.sport) return false;
    const jour = cleJour(date(e.debut));
    const nom = nomEvenement(e);
    return jour >= debut && jour <= fin && (nom === c.nom || nom.startsWith(c.nom + ' · '));
  });
}

/** Met à jour les choix avec les données publiées (nouvelle date, nouvel identifiant) et retire ceux passés depuis plus d'une semaine. */
export function actualiser(choix) {
  const tous = tousLesEvenements();
  const limite = Date.now() - JOURS_APRES * 864e5;
  const vus = new Set();
  return choix.map((c) => {
    const trouves = ETAT.parSport.has(c.sport) ? retrouver(c, tous) : [];
    return trouves.length === 1 ? choixProgramme(trouves[0], nomEvenement(trouves[0])) || c : c;
  }).filter((c) => {
    if (vus.has(c.id) || (ETAT.parSport.has(c.sport) && date(c.fin) < limite)) return false;
    vus.add(c.id);
    return true;
  });
}

function boutons(c, e) {
  return h('div', { class: 'boutons-ligne' }, [
    e ? lienAgenda(e) : null,
    h('button', { type: 'button', class: 'bouton-ligne', 'aria-label': `Retirer de mon programme : ${c.nom}`, onclick: () => ACTIONS.basculerProgramme(c) },
      [icone('croix', 16), h('span', { texte: 'Retirer' })]),
  ]);
}

/** Un choix que les données ne montrent plus : il reste affiché tel qu'il a été enregistré. */
function ligneAbsente(c) {
  return h('li', { class: 'ligne' }, [
    h('div', { class: 'ligne-gauche' }, caseEvenement({ type: 'epreuve', sport: c.sport, debut: c.date, fin: c.fin }, true)),
    h('div', { class: 'ligne-corps' }, [
      h('p', { class: 'equipe', texte: c.nom }), nomDuSport(c.sport),
      h('p', { class: 'a-confirmer', texte: ETAT.parSport.has(c.sport) ? 'Plus publié par la source : date à vérifier.' : 'Détails non chargés : vérifiez votre connexion.' }),
      boutons(c, null),
    ]),
  ]);
}

export function rendre(ctx) {
  const choix = ctx.prefs.programme;
  let contenu;
  if (!choix.length) {
    contenu = h('div', {}, [vide('Votre programme est vide. Dans l’Agenda, touchez «\u00a0À\u00a0voir\u00a0» sous la date d’un match ou d’une course\u00a0: il s’affichera ici, avec les chaînes.',
      h('a', { href: '#agenda', class: 'bouton-plein', texte: 'Choisir dans l’Agenda' }))]);
  } else if (choix.some((c) => !ETAT.parSport.has(c.sport) && !ETAT.enErreur.has(c.sport))) {
    contenu = h('div', {}, vide('Chargement de votre programme…'));
  } else {
    const tous = tousLesEvenements();
    const aVenir = [];
    const passes = [];
    for (const c of choix) {
      const trouves = retrouver(c, tous);
      if (!trouves.length) (date(c.fin) >= ETAT.maintenant || cleJour(date(c.fin)) === cleJour(ETAT.maintenant) ? aVenir : passes).push({ quand: c.date, ligne: () => ligneAbsente(c) });
      for (const e of trouves) {
        const actions = boutons(c, e);
        if (estResultat(e)) passes.push({ quand: e.debut, ligne: () => (e.type === 'match' ? ligneScore(e, { actions }) : ligneEpreuveResultat(e, { actions })) });
        else (estAVenir(e) || date(e.fin || e.debut) > ETAT.maintenant ? aVenir : passes).push({ quand: e.debut, ligne: () => ligneEvenement(e, { actions }) });
      }
    }
    const liste = (l) => h('ul', { class: 'lignes' }, l.map((x) => x.ligne()));
    aVenir.sort((a, b) => (a.quand < b.quand ? -1 : 1));
    passes.sort((a, b) => (a.quand > b.quand ? -1 : 1));
    contenu = h('div', {}, [
      aVenir.length ? liste(aVenir) : vide('Plus rien à venir dans votre programme.', h('a', { href: '#agenda', class: 'bouton-plein', texte: 'Choisir dans l’Agenda' })),
      passes.length ? h('section', { class: 'bloc', 'aria-label': 'Déjà passés' }, [titre2('Déjà passés'), liste(passes),
        h('p', { class: 'aide', texte: 'Retirés tout seuls une semaine après.' })]) : null,
    ]);
  }
  return { titre: 'Programme', titreDoc: 'Mon programme', contenu };
}
