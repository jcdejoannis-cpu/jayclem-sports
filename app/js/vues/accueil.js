// Accueil : l'essentiel. « Ce soir et ce week-end » (mes favoris et près de chez moi), puis une carte par favori.
import { h, icone, date, cleJour, heure, sansHeure, jourCourt } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir, estResultat, estEquipe, estEdf, partiesEdf, suivisDe, concerne, suiviConnu, sportDuSuivi, nomSuivi, cotesDansMesVilles,
  jourAffiche, procheDeMesVilles, texteDistance, analyseEquipe, analyseAthlete, equipeParId, personnes, idAthlete, rang, noteAncienne } from '../modele.js';
import { ligneEvenement, parJours, titre2, vide, lienFavori, tuilesForme, tuilesPlaces } from '../composants.js';
import { pourFavori } from './filtres.js';

const NB_CARTES = 20;  // 8 jusqu'au 23/12/2026 : un favori ajouté pouvait rester caché
let toutesLesCartes = false;

/** Match joué dans mes villes ou dans le rayon choisi, épreuve en France tout près : « À Briançon · à 60 km de Gap ». */
function presDeChezMoi(e) {
  if (!ETAT.prefs.sports.includes(e.sport)) return null;
  const ville = e.type === 'match' ? e.ville_domicile : e.ville;
  const p = procheDeMesVilles(ville);
  return p ? `À ${ville}${p.km > 0 ? ` · ${texteDistance(p)}` : ''}` : null;
}

/** Aujourd'hui, puis vendredi, samedi et dimanche de cette semaine (heure de Paris). */
function joursDuWeekend() {
  const m = ETAT.maintenant;
  const jour = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].indexOf(new Intl.DateTimeFormat('en-US', { timeZone: 'Europe/Paris', weekday: 'short' }).format(m));
  const jours = new Set([cleJour(m)]);
  for (let j = Math.max(jour, 4); j <= 6; j += 1) jours.add(cleJour(new Date(m.getTime() + (j - jour) * 864e5)));
  return jours;
}

function blocWeekend(evts) {
  const utiles = evts.filter((e) => suivisDe(e).length || presDeChezMoi(e));
  const jours = joursDuWeekend();
  const liste = utiles.filter((e) => jours.has(cleJour(jourAffiche(e))));
  const dessiner = (caseJour) => (e) => ligneEvenement(e, { pour: suivisDe(e).length ? pourFavori(e) : presDeChezMoi(e), sport: true, caseJour });
  if (liste.length) return h('div', {}, parJours(liste, dessiner(false)));
  if (!utiles.length) return h('p', { class: 'aide marge', texte: ETAT.parSport.size ? 'Rien d’annoncé pour vos favoris ni près de chez vous.' : 'Chargement…' });
  return h('div', {}, [h('p', { class: 'aide marge', texte: 'Rien d’ici dimanche. Ensuite :' }), h('ul', { class: 'lignes' }, utiles.slice(0, 3).map(dessiner(true)))]);
}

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
  return h('li', { class: 'resume-favori' }, h('a', { href: lienFavori(id), class: 'resume-lien' }, [
    h('div', { class: 'resume-tete' }, [
      h('span', { class: 'resume-nom' }, [sportId ? icone(sportId, 18) : null, h('span', { texte: nomSuivi(id) })]),
      formeDe(id),
    ]),
    prochain ? ligne(prochain, texteProchain(prochain), 'Prochain : ', ' resume-prochain') : h('p', { class: 'resume-ligne aide', texte: 'Pas de date à venir publiée.' }),
    dernier ? ligne(dernier, texteResultat(id, dernier), 'Dernier : ') : null,
    ancienne ? h('p', { class: 'resume-ancien', texte: ancienne }) : null,
    h('span', { class: 'resume-fleche', 'aria-hidden': 'true' }, icone('suite', 18)),
  ]));
}

function blocFavoris(ctx, tous) {
  const suivis = ctx.prefs.suivis;
  if (!suivis.length) {
    return vide('Touchez un cœur à côté d’une équipe, d’un athlète ou d’une compétition : tout ce qui le concerne arrivera ici.',
      h('a', { href: '#suivis', class: 'bouton-plein', texte: 'Choisir mes favoris' }));
  }
  if (!ETAT.parSport.size) return vide('Chargement…');
  // Les favoris qui jouent bientôt d'abord ; ceux sans date à venir à la fin.
  const cartes = suivis.filter(suiviConnu).map((id) => {
    const evts = tous.filter((e) => concerne(id, e));
    return { id, prochain: evts.find(estAVenir) || null, dernier: evts.filter(estResultat).pop() || null };
  }).sort((a, b) => (a.prochain && b.prochain ? (a.prochain.debut < b.prochain.debut ? -1 : a.prochain.debut > b.prochain.debut ? 1 : 0) : Boolean(b.prochain) - Boolean(a.prochain)));
  const montrees = toutesLesCartes ? cartes : cartes.slice(0, NB_CARTES);
  return h('div', {}, [h('ul', { class: 'resumes' }, montrees.map(carteFavori)),
    cartes.length > montrees.length ? h('button', { type: 'button', class: 'bouton-plus', onclick: () => { toutesLesCartes = true; ctx.rendre(); },
      texte: `Voir mes ${cartes.length} favoris` }) : null]);
}

export function rendre(ctx) {
  const tous = tousLesEvenements();
  const contenu = h('div', {}, [
    h('section', { class: 'bloc bloc-weekend', 'aria-label': 'Ce soir et ce week-end' }, [titre2('Ce soir et ce week-end'), blocWeekend(tous.filter(estAVenir))]),
    h('section', { class: 'bloc bloc-res', 'aria-label': 'Mes favoris' }, [titre2('Mes favoris'), blocFavoris(ctx, tous)]),
  ]);
  return { titre: 'Accueil', surTitre: 'JayClem Sports · ' + ctx.prefs.villes.join(' · '), contenu };
}
