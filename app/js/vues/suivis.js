// Mes favoris : équipes (dont équipes de France), athlètes et compétitions ; puis villes, sports et thème.
import { nomPays } from '../pays.js';
import { h, icone, lienExterne } from '../outils.js';
import { ETAT, familles, nomSport, nomCourtSport, nomLongSport, estEdf, partiesEdf, estEquipe, equipeParId, athleteParId, competition, nomSuivi, suiviConnu, sportDuSuivi, GENRE_EDF,
  clubsPresDeMoi, idEquipe, texteDistance, NOM_LIEN_CLUB } from '../modele.js';
import { titre2, segment, lienFiche, coeur } from '../composants.js';
import { RAYONS } from '../preferences.js';
import { choisirVille, choisirEquipe, choisirAthlete, choisirCompetition, choisirEquipeDeFrance } from './choisir.js';

function ligneSuivi(id, nom, detail, fiche) {
  return h('li', { class: 'suivi' }, [
    h(fiche ? 'a' : 'div', { href: fiche, class: 'suivi-lien' }, [h('span', { class: 'suivi-nom', texte: nom }), detail ? h('span', { class: 'suivi-detail', texte: detail }) : null]),
    coeur(id, nom),
  ]);
}

export function grilleSports(ctx) {
  const tuile = (s) => {
    const on = ctx.prefs.sports.includes(s.id);
    return h('button', { type: 'button', class: 'tuile-sport' + (on ? ' actif' : ''), 'aria-pressed': on ? 'true' : 'false', 'aria-label': nomLongSport(s.id),
      onclick: () => ctx.majPrefs({ sports: on ? ctx.prefs.sports.filter((x) => x !== s.id) : ctx.prefs.sports.concat(s.id) }) },
    [icone(s.id, 26), h('span', { texte: nomCourtSport(s.id) })]);
  };
  // Les sports sont rangés par famille (Football, Cyclisme, Ski…), comme les filtres de l'Agenda.
  const groupes = familles().map((fa) => ({ fa, sports: ETAT.index.sports.filter((s) => s.famille === fa.id) })).filter((g) => g.sports.length);
  const sans = ETAT.index.sports.filter((s) => !groupes.some((g) => g.sports.includes(s)));  // ancien index en cache : sans famille
  if (sans.length) groupes.push({ fa: { nom: 'Autres sports' }, sports: sans });
  return h('div', { role: 'group', 'aria-label': 'Mes sports' }, groupes.map((g) => h('div', {}, [
    groupes.length > 1 ? h('p', { class: 'sous-titre-famille', texte: g.fa.nom }) : null,
    h('div', { class: 'grille-sports' }, g.sports.map(tuile)),
  ])));
}

export function puceVilles(ctx) {
  return h('ul', { class: 'puces-villes' }, [
    ...ctx.prefs.villes.map((v, i) => h('li', { class: 'puce-ville' }, [
      h('span', { texte: v }), i === 0 ? h('span', { class: 'note', texte: ' (principale)' })
        : h('button', { type: 'button', class: 'lien-discret petit', 'aria-label': `Faire de ${v} ma ville principale`,
          onclick: () => ctx.majPrefs({ villes: [v, ...ctx.prefs.villes.filter((x) => x !== v)] }), texte: 'Principale' }),
      ctx.prefs.villes.length > 1 ? h('button', { type: 'button', class: 'bouton-icone petit', 'aria-label': `Retirer ${v}`,
        onclick: () => ctx.majPrefs({ villes: ctx.prefs.villes.filter((x) => x !== v) }) }, icone('croix', 16)) : null,
    ])),
    h('li', {}, h('button', { type: 'button', class: 'puce-ajout', onclick: () => choisirVille(ctx) }, [icone('plus', 16), h('span', { texte: 'Ville' })])),
  ]);
}

function ligneClub({ club, proche }) {
  const equipe = club.equipes.map((n) => equipeParId(idEquipe(club.sport, n)) || equipeParId(idEquipe(club.sport, n, 'femmes'))).find(Boolean);
  const detail = [nomSport(club.sport), proche.km > 0 ? `${club.ville}, ${texteDistance(proche)}` : club.ville].filter(Boolean).join(' · ');
  const corps = [h('span', { class: 'suivi-nom', texte: club.nom }), h('span', { class: 'suivi-detail', texte: detail })];
  const premier = club.liens[0];
  return h('li', { class: 'suivi' }, [
    equipe ? h('a', { href: lienFiche('equipe', equipe.id), class: 'suivi-lien' }, corps) : h('div', { class: 'suivi-lien' }, corps),
    equipe ? coeur(equipe.id, equipe.nom) : null,
    premier ? lienExterne(premier.url, 'Actus', 'lien-ext', `${NOM_LIEN_CLUB[premier.type] || 'Page du club'} de ${club.nom} (nouvel onglet)`) : null,
  ]);
}

const boutonAjout = (texte, action, ico = 'plus') => h('button', { type: 'button', class: 'puce-ajout', onclick: action }, [icone(ico, 16), h('span', { texte })]);

export function rendre(ctx) {
  const p = ctx.prefs;
  const equipes = [];
  const individuels = [];
  for (const id of p.suivis) {
    if (estEdf(id)) {
      const { sport, g } = partiesEdf(id);
      const l = ligneSuivi(id, nomSuivi(id), g === 'm' ? nomSport(sport) : `${nomSport(sport)} · ${GENRE_EDF[g]}`, lienFiche('equipe', id));
      (estEquipe(sport) ? equipes : individuels).push(l);
    } else if (id.startsWith('comp:')) {
      const c = competition(id.slice(5));
      if (c) individuels.push(ligneSuivi(id, c.nom, 'Compétition · ' + nomSport(c.sport), lienFiche('competition', c.id)));
    } else if (equipeParId(id)) {
      const e = equipeParId(id);
      equipes.push(ligneSuivi(id, e.nom, [nomSport(e.sport), e.ville].filter(Boolean).join(' · '), lienFiche('equipe', id)));
    } else if (athleteParId(id)) {
      const a = athleteParId(id);
      individuels.push(ligneSuivi(id, a.nom, [nomSport(a.sport), nomPays(a.nation)].filter(Boolean).join(' · '), lienFiche('athlete', id)));
    }
    if (!suiviConnu(id)) individuels.push(ligneSuivi(id, nomSuivi(id), [nomSport(sportDuSuivi(id)), 'aucune donnée pour l’instant'].filter(Boolean).join(' · '), null));
  }
  const contenu = h('div', { class: 'suivis' }, [
    h('section', { class: 'bloc' }, [titre2('Mes équipes'),
      equipes.length ? h('ul', { class: 'liste-suivis' }, equipes) : h('p', { class: 'aide', texte: 'Aucune équipe pour l’instant.' }),
      h('div', { class: 'ajouts' }, [boutonAjout('Une équipe', () => choisirEquipe(ctx)), boutonAjout('Une équipe de France', () => choisirEquipeDeFrance(ctx), 'france')])]),
    h('section', { class: 'bloc' }, [titre2('Mes athlètes et compétitions'),
      individuels.length ? h('ul', { class: 'liste-suivis' }, individuels) : h('p', { class: 'aide', texte: 'Aucun athlète ni compétition pour l’instant.' }),
      h('div', { class: 'ajouts' }, [boutonAjout('Un athlète', () => choisirAthlete(ctx)), boutonAjout('Une compétition', () => choisirCompetition(ctx))])]),
    h('section', { class: 'bloc' }, [titre2('Mes villes'), puceVilles(ctx),
      h('p', { class: 'aide', texte: '« Près de chez moi » montre aussi les matchs et épreuves autour de vos villes :' }),
      segment('Rayon autour de mes villes', RAYONS.map((r) => ({ id: String(r), label: r ? `${r} km` : 'Ma ville' })),
        String(p.rayon), (r) => ctx.majPrefs({ rayon: Number(r) }), 'segment-large')]),
    h('section', { class: 'bloc' }, [titre2('Clubs près de chez moi'), ...(() => {
      const clubs = clubsPresDeMoi();
      return clubs.length ? [h('ul', { class: 'liste-suivis' }, clubs.map(ligneClub))]
        : [h('p', { class: 'aide', texte: 'Aucun club local connu autour de vos villes pour l’instant.' })];
    })()]),
    h('section', { class: 'bloc' }, [titre2('Mes sports'), h('p', { class: 'aide', texte: 'Ils apparaissent dans « Tout », dans l’Agenda et les Résultats.' }), grilleSports(ctx)]),
    h('section', { class: 'bloc' }, [titre2('Affichage'), segment('Thème', [{ id: 'sombre', label: 'Sombre', icone: 'lune' }, { id: 'clair', label: 'Clair', icone: 'soleil' }],
      p.theme, (t) => ctx.majPrefs({ theme: t }), 'segment-large')]),
    h('section', { class: 'bloc' }, [titre2('Mes données'),
      h('p', { class: 'aide', texte: 'Vos choix restent sur ce téléphone. Aucun compte, aucun envoi : la position GPS sert seulement à trouver la ville la plus proche.' }),
      h('div', { class: 'ajouts' }, [
        h('a', { href: '#bienvenue', class: 'puce-ajout', texte: 'Revoir le premier écran' }),
        h('button', { type: 'button', class: 'puce-ajout', onclick: () => {
          if (window.confirm('Effacer vos villes, sports et favoris de ce téléphone ?')) {
            try { localStorage.clear(); } catch { /* rien */ }
            location.hash = '#accueil'; location.reload();
          }
        }, texte: 'Effacer mes choix' }),
      ])]),
  ]);
  return { titre: 'Mes favoris', contenu };
}
