// Mes favoris : une carte par favori (forme, prochain rendez-vous, dernier résultat), puis sports, thème et données.
import { h, icone, date, cleJour, heure, sansHeure, jourCourt } from '../outils.js';
import { ETAT, familles, nomSport, nomCourtSport, nomLongSport, tousLesEvenements, estAVenir, estResultat, estEquipe, estEdf, partiesEdf, concerne, suiviConnu, sportDuSuivi, nomSuivi,
  jourAffiche, analyseEquipe, analyseAthlete, equipeParId, personnes, idAthlete, rang, noteAncienne } from '../modele.js';
import { titre2, segment, coeur, lienFavori, tuilesForme, tuilesPlaces } from '../composants.js';
import { choisirEquipe, choisirAthlete, choisirCompetition, choisirEquipeDeFrance } from './choisir.js';

// ---------------------------------------------------------------- une carte par favori
/** Forme d'un favori : tuiles (V/N/D ou places), ou null (compétition, équipe de France d'un sport individuel). */
function formeDe(id) {
  if (id.startsWith('comp:')) return null;
  if (estEdf(id)) {
    const { sport, g } = partiesEdf(id);
    const a = estEquipe(sport) ? analyseEquipe(sport, 'France', g === 'f' ? 'femmes' : 'hommes') : null;
    return a ? tuilesForme(a.forme) : null;
  }
  const eq = equipeParId(id);
  if (eq) {
    const a = analyseEquipe(eq.sport, eq.nom, eq.genre);
    return a ? tuilesForme(a.forme) : null;
  }
  const a = analyseAthlete(id);
  return a ? tuilesPlaces(a.rangs) : null;
}

/** Une phrase courte pour un résultat, vu depuis ce favori : « Gap 3–2 Rouen », « 11e · Sprint », « Sprint · meilleur Français : 2e X ». */
function texteResultat(id, e) {
  if (e.type === 'match') return `${e.domicile} ${e.score_domicile}–${e.score_exterieur} ${e.exterieur}`;
  const r = e.resultat || {};
  if (!estEdf(id) && !id.startsWith('comp:')) {
    const p = personnes(e).find((x) => idAthlete(e.sport, x.nom) === id);
    if (p) return `${rang(p.rang)} · ${e.nom}`;
  }
  if (estEdf(id) && (r.francais || []).length) return `${e.nom} · meilleur Français : ${rang(r.francais[0].rang)} ${r.francais[0].nom}`;
  if ((r.podium || []).length) return `${e.nom} · 1er ${r.podium[0].nom}`;
  return e.nom;
}

function texteProchain(e) {
  const quoi = e.type === 'match' ? `${e.domicile} – ${e.exterieur}` : [e.nom, e.ville].filter(Boolean).join(', ');
  const quand = sansHeure(e.debut) || (e.fin && cleJour(date(e.fin)) !== cleJour(date(e.debut))) ? '' : `${heure(date(e.debut))} · `;
  const tv = (e.tv || []).map((c) => c.chaine).join(', ');
  return `${quand}${quoi}${tv ? ` · ${tv}` : ''}`;
}

/** Une carte cliquable : forme, prochain rendez-vous, dernier résultat. Elle mène à la fiche du favori. */
function carteFavori({ id, prochain, dernier }) {
  const sportId = sportDuSuivi(id);
  const ancienne = dernier ? noteAncienne(dernier) : null;
  const ligne = (e, texte, avant, classe = '') => h('p', { class: 'resume-ligne' + classe }, [h('span', { class: 'resume-quand', texte: avant + jourCourt(jourAffiche(e), ETAT.maintenant) }), texte]);
  const eq = equipeParId(id);
  return h('li', { class: 'resume-favori' }, [h('a', { href: lienFavori(id), class: 'resume-lien' }, [
    h('div', { class: 'resume-tete' }, [
      h('span', { class: 'resume-nom' }, [sportId ? icone(sportId, 18) : null, h('span', { texte: nomSuivi(id) }),
        eq && eq.genre === 'femmes' ? h('abbr', { class: 'mention-f', title: 'Équipe féminine', texte: 'F' }) : null]),
      formeDe(id),
    ]),
    prochain ? ligne(prochain, texteProchain(prochain), 'Prochain : ', ' resume-prochain') : h('p', { class: 'resume-ligne aide', texte: 'Pas de date à venir publiée.' }),
    dernier ? ligne(dernier, texteResultat(id, dernier), 'Dernier : ') : null,
    ancienne ? h('p', { class: 'resume-ancien', texte: ancienne }) : null,
    h('span', { class: 'resume-fleche', 'aria-hidden': 'true' }, icone('suite', 18)),
  ]), coeur(id, nomSuivi(id))]);
}

/** Mes favoris en cartes : ceux qui jouent bientôt d'abord, ceux sans date à venir ensuite, puis ceux sans aucune donnée. */
function blocFavoris(ctx) {
  const { suivis } = ctx.prefs;
  if (!suivis.length) return h('p', { class: 'aide', texte: 'Aucun favori pour l’instant. Ajoutez une équipe ci-dessus, ou touchez un cœur dans l’Agenda ou les Résultats.' });
  const tous = tousLesEvenements();
  const cartes = suivis.filter(suiviConnu).map((id) => {
    const evts = tous.filter((e) => concerne(id, e));
    return { id, prochain: evts.find(estAVenir) || null, dernier: evts.filter(estResultat).pop() || null };
  }).sort((a, b) => (a.prochain && b.prochain ? (a.prochain.debut < b.prochain.debut ? -1 : a.prochain.debut > b.prochain.debut ? 1 : 0) : Boolean(b.prochain) - Boolean(a.prochain)));
  const inconnus = suivis.filter((id) => !suiviConnu(id));
  return h('div', {}, [
    h('ul', { class: 'resumes' }, cartes.map(carteFavori)),
    inconnus.length ? h('ul', { class: 'liste-suivis' }, inconnus.map((id) => h('li', { class: 'suivi' }, [
      h('div', { class: 'suivi-lien' }, [h('span', { class: 'suivi-nom', texte: nomSuivi(id) }), h('span', { class: 'suivi-detail', texte: [nomSport(sportDuSuivi(id)), 'aucune donnée pour l’instant'].filter(Boolean).join(' · ') })]),
      coeur(id, nomSuivi(id))]))) : null,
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

const boutonAjout = (texte, action, ico = 'plus') => h('button', { type: 'button', class: 'puce-ajout', onclick: action }, [icone(ico, 16), h('span', { texte })]);

export function rendre(ctx) {
  const p = ctx.prefs;
  const contenu = h('div', { class: 'suivis' }, [
    h('section', { class: 'bloc bloc-favoris', 'aria-label': 'Mes favoris' }, [
      h('div', { class: 'ajouts', role: 'group', 'aria-label': 'Ajouter un favori' }, [boutonAjout('Une équipe', () => choisirEquipe(ctx)), boutonAjout('Une équipe de France', () => choisirEquipeDeFrance(ctx), 'france'),
        boutonAjout('Un athlète', () => choisirAthlete(ctx)), boutonAjout('Une compétition', () => choisirCompetition(ctx))]),
      blocFavoris(ctx)]),
    h('section', { class: 'bloc' }, [titre2('Mes sports'), h('p', { class: 'aide', texte: 'Pour les voir en entier : bouton « + » de l’Agenda ou des Résultats.' }), grilleSports(ctx)]),
    h('section', { class: 'bloc' }, [titre2('Affichage'), segment('Thème', [{ id: 'sombre', label: 'Sombre', icone: 'lune' }, { id: 'clair', label: 'Clair', icone: 'soleil' }],
      p.theme, (t) => ctx.majPrefs({ theme: t }), 'segment-large')]),
    h('section', { class: 'bloc' }, [titre2('Mes données'),
      h('p', { class: 'aide', texte: 'Vos choix restent sur ce téléphone. Aucun compte, aucun envoi.' }),
      h('div', { class: 'ajouts' }, [
        h('a', { href: '#bienvenue', class: 'puce-ajout', texte: 'Revoir le premier écran' }),
        h('button', { type: 'button', class: 'puce-ajout', onclick: () => {
          if (window.confirm('Effacer vos favoris et vos sports de ce téléphone ?')) {
            try { localStorage.clear(); } catch { /* rien */ }
            location.hash = '#agenda'; location.reload();
          }
        }, texte: 'Effacer mes choix' }),
      ])]),
  ]);
  return { titre: 'Mes favoris', contenu };
}
