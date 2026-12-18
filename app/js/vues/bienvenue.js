// Premier lancement : 3 écrans qu'on peut passer (mes villes, mes sports, à suivre).
import { h, icone } from '../outils.js';
import { ETAT, nomSport, nomEdf, estEquipe, GENRE_EDF, athletesDuSport, assurerAthletes } from '../modele.js';
import { puceVilles, grilleSports } from './suivis.js';
import { choisirVille } from './choisir.js';

const ETAPES = {
  1: { titre: 'Mes villes', texte: 'Pour voir les matchs à domicile et à l’extérieur près de chez vous.' },
  2: { titre: 'Mes sports', texte: 'Touchez ceux que vous voulez suivre. Vous pourrez changer à tout moment.' },
  3: { titre: 'À suivre', texte: 'Des équipes et des athlètes choisis selon vos villes et vos sports.' },
};

const MAX_SUGGESTIONS_ATHLETES = 12;

function suggestions(ctx) {
  const p = ctx.prefs;
  const groupes = [];
  for (const ville of p.villes) {
    const eqs = ETAT.index.equipes.filter((e) => e.ville === ville && p.sports.includes(e.sport));
    if (eqs.length) groupes.push({ titre: `À ${ville}`, items: eqs.map((e) => [e.id, e.nom, nomSport(e.sport) + (e.genre === 'femmes' ? ' · Femmes' : '')]) });
  }
  const edf = ETAT.index.equipesDeFrance.filter((e) => p.sports.includes(e.sport))
    .map((e) => [e.id, nomEdf(e.id), `${nomSport(e.sport)} · ${e.genre === 'm' ? 'Pilotes français' : GENRE_EDF[e.genre]}${estEquipe(e.sport) || e.genre === 'm' ? '' : ' · tous les Français'}`]);
  if (edf.length) groupes.push({ titre: 'Équipes de France', items: edf });
  // Athlètes français : les mieux classés de chaque sport choisi (12 au plus), pas des milliers.
  const fr = p.sports.flatMap((s) => athletesDuSport(s).filter((a) => a.nation === 'FRA')
    .sort((a, b) => (a.niveau === 'international' ? 0 : 1) - (b.niveau === 'international' ? 0 : 1))).slice(0, MAX_SUGGESTIONS_ATHLETES);
  if (fr.length) groupes.push({ titre: 'Athlètes français', items: fr.map((a) => [a.id, a.nom, nomSport(a.sport)]) });
  return groupes;
}

export function rendre(ctx, etape) {
  const e = ETAPES[etape] ? etape : 1;
  const finir = () => { ctx.majPrefs({ bienvenueFaite: true }); ctx.aller('#accueil'); };
  const tete = h('div', { class: 'bienvenue-tete' }, [
    h('div', { class: 'bienvenue-haut' }, [
      h('span', { class: 'marque' }, [h('span', { class: 'logo', 'aria-hidden': 'true', texte: 'JC' }), h('span', { class: 'marque-nom', texte: 'JayClem Sports' })]),
      h('button', { type: 'button', class: 'lien-discret', onclick: finir, texte: 'Passer' }),
    ]),
    h('div', { class: 'barres', 'aria-hidden': 'true' }, [1, 2, 3].map((i) => h('span', { class: 'barre' + (i <= e ? ' faite' : '') }))),
    h('p', { class: 'sur-titre', texte: `Étape ${e} sur 3` }),
    h('h1', { class: 'titre-1', texte: ETAPES[e].titre }),
    h('p', { class: 'fiche-sous', texte: ETAPES[e].texte }),
  ]);
  let corps;
  if (e === 1) {
    corps = h('div', {}, [
      h('button', { type: 'button', class: 'bouton-clair large', onclick: () => choisirVille(ctx) }, [icone('cible', 20), h('span', { texte: 'Me localiser ou chercher une ville' })]),
      h('p', { class: 'aide', texte: 'Votre position reste sur le téléphone : seul le nom de la ville est gardé.' }),
      h('h2', { class: 'titre-2', texte: 'Mes villes' }),
      puceVilles(ctx),
    ]);
  } else if (e === 2) {
    corps = h('div', {}, [grilleSports(ctx), h('p', { class: 'aide', texte: 'Ski : alpin et biathlon pour l’instant, le nordique et le freestyle arrivent plus tard.' })]);
  } else {
    // listes officielles des sports choisis, chargées une fois (sans réseau : athlètes des résultats seulement)
    Promise.all(ctx.prefs.sports.map(assurerAthletes)).then((r) => { if (r.some(Boolean)) ctx.rendre(); });
    const groupes = suggestions(ctx);
    corps = groupes.length ? h('div', {}, groupes.map((g) => h('section', { class: 'bloc' }, [
      h('h2', { class: 'titre-2', texte: g.titre }),
      h('ul', { class: 'liste-coches' }, g.items.map(([id, nom, detail]) => {
        const on = ctx.prefs.suivis.includes(id);
        return h('li', {}, h('button', { type: 'button', class: 'coche-ligne', role: 'checkbox', 'aria-checked': on ? 'true' : 'false', onclick: () => ctx.basculerSuivi(id) }, [
          h('span', { class: 'coche' + (on ? ' actif' : '') }, on ? icone('coche', 18) : null),
          h('span', { class: 'choix-txt' }, [h('span', { class: 'choix-nom', texte: nom }), h('span', { class: 'choix-detail', texte: detail })]),
        ]));
      })),
    ]))) : h('p', { class: 'aide', texte: 'Pas encore de suggestion pour vos villes et sports. Vous pourrez en ajouter dans « Mes suivis ».' });
  }
  const pied = h('div', { class: 'bienvenue-pied' }, [
    e > 1 ? h('a', { href: `#bienvenue-${e - 1}`, class: 'bouton-cadre', texte: 'Retour' }) : null,
    e < 3 ? h('a', { href: `#bienvenue-${e + 1}`, class: 'bouton-plein large', texte: 'Suivant' })
      : h('button', { type: 'button', class: 'bouton-plein large', onclick: finir, texte: 'C’est parti' }),
  ]);
  return { tete, contenu: h('div', { class: 'bienvenue-corps' }, [corps, pied]) };
}
