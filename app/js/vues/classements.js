// Classements publiés par les sources (data/competitions/<id>.json) : tableau complet dans la fiche d'une compétition,
// et petit classement (5 lignes autour de mes favoris) en haut des Résultats et des fiches.
import { h, icone, date, jourCourt } from '../outils.js';
import { chargerClassement } from '../donnees.js';
import { ETAT, tousLesEvenements, competition, estEquipe, estEdf, partiesEdf, equipeParId, genreAthlete, idEquipe, idAthlete, concerne, sportDuSuivi, nomSport } from '../modele.js';
import { lienFiche, vide } from '../composants.js';

const LIGNES_COURTES = 5;
const JOURS_FRAIS = 2;          // au-delà, la date du classement est écrite (source en panne)
const lus = new Map();          // chemin -> données | 'charge' | 'erreur'
const RANGEE = { cle: '', defilement: 0 };  // position de la rangée de petits classements, gardée quand l'écran est redessiné
/** Rubrique ouverte dans la fiche d'une compétition (« Classement complet » ouvre directement le classement). */
export const RUBRIQUE = { competition: 'calendrier' };

/** Classement d'une compétition : données, 'charge' (en cours) ou 'erreur'. Chargé à la première demande, puis l'écran est redessiné. */
function lire(ctx, c) {
  const etat = lus.get(c.classement);
  if (etat) return etat;
  lus.set(c.classement, 'charge');
  chargerClassement(c.classement).then((d) => lus.set(c.classement, d), () => lus.set(c.classement, 'erreur')).then(() => redessiner(ctx));
  return 'charge';
}
let attente = 0;
/** Plusieurs classements arrivent souvent ensemble : l'écran n'est redessiné qu'une fois. */
function redessiner(ctx) { clearTimeout(attente); attente = setTimeout(() => ctx.rendre(), 40); }
/** Le réseau est revenu : on redemande les classements qui n'avaient pas pu être lus. */
export const oublierEchecs = () => { for (const [k, v] of lus) if (v === 'erreur') lus.delete(k); };

/** Identifiant de favori d'une ligne : l'équipe, ou l'athlète. « France » : l'équipe de France. */
function idsLigne(c, ligne) {
  if (!estEquipe(c.sport)) return [idAthlete(c.sport, ligne.nom)];
  const ids = [idEquipe(c.sport, ligne.nom, c.genre)];
  if (ligne.nom === 'France') ids.push(`edf-${c.sport}-${c.genre === 'femmes' ? 'f' : 'h'}`);
  return ids;
}
const estSuivie = (c, ligne, suivis) => idsLigne(c, ligne).some((id) => suivis.includes(id));

/** Un classement qui n'est pas du jour est signalé : source en panne, ou dernière journée pas encore comptée. */
function fraicheur(d) {
  const ancien = d.collecteLe && ETAT.maintenant - date(d.collecteLe) > JOURS_FRAIS * 864e5;
  if (!ancien && !d.enRetard) return null;
  return h('p', { class: 'note-classement', texte: ancien ? `Classement du ${jourCourt(date(d.collecteLe), ETAT.maintenant)} : la source ne répond plus depuis.` : 'Les tout derniers matchs n’y sont pas encore.' });
}

function tableau(c, lignes, { suivis, court = false }) {
  const joues = !court && lignes.some((l) => l.joues !== null);
  return h('table', { class: 'tableau' + (court ? ' tableau-court' : '') }, [
    h('thead', { class: court ? 'lecture-seule' : null }, h('tr', {}, [h('th', { scope: 'col', texte: 'Pos.' }), h('th', { scope: 'col', texte: estEquipe(c.sport) ? 'Équipe' : 'Nom' }),
      joues ? h('th', { scope: 'col', class: 'nombre', title: 'Matchs joués', texte: 'J' }) : null, h('th', { scope: 'col', class: 'nombre', texte: 'Pts' })])),
    h('tbody', {}, lignes.map((l) => {
      const mien = estSuivie(c, l, suivis);
      const detail = [l.nation, l.equipe].filter(Boolean).join(' · ');
      return h('tr', { class: mien ? 'mien' : l.nation === 'FRA' ? 'fr' : null }, [
        h('td', { class: 'pos', texte: l.rang }),
        h('td', {}, [h('span', { class: 'tableau-nom' }, [l.nom, mien ? ['\u00a0', icone('coeur', 14, 'ico coeur-ligne'), h('span', { class: 'lecture-seule', texte: '(favori)' })] : null]),
          !court && detail ? h('span', { class: 'tableau-detail', texte: detail }) : null]),
        joues ? h('td', { class: 'nombre joues', texte: l.joues === null ? '' : l.joues }) : null,
        h('td', { class: 'nombre' }, [l.points, court ? h('span', { class: 'unite', texte: ' pts' }) : null]),
      ]);
    })),
  ]);
}

/** Classement complet, pour la fiche de la compétition ; les tableaux (poules) où j'ai un favori passent devant. */
export function classementComplet(ctx, c) {
  const d = lire(ctx, c);
  if (d === 'charge') return vide('Chargement du classement…');
  if (d === 'erreur' || !d.tableaux.length) return vide('Classement indisponible pour le moment.');
  const { suivis } = ctx.prefs;
  const mien = (t) => t.lignes.some((l) => estSuivie(c, l, suivis));
  const ordre = [...d.tableaux].sort((a, b) => mien(b) - mien(a));
  return h('div', {}, [fraicheur(d), ordre.map((t) => h('section', { class: 'classement' }, [h('h2', { class: 'titre-3', texte: t.titre }), tableau(c, t.lignes, { suivis })]))]);
}

/** Les 5 lignes à montrer : autour de la première ligne suivie, en gardant si possible les autres ; sinon les 5 premières. */
export function fenetre(lignes, suivie) {
  const n = LIGNES_COURTES;
  const places = lignes.map((l, i) => (suivie(l) ? i : -1)).filter((i) => i >= 0);
  if (!places.length || lignes.length <= n) return lignes.slice(0, n);
  const groupe = places.filter((i) => i - places[0] < n);
  const milieu = Math.floor((groupe[0] + groupe[groupe.length - 1]) / 2);
  const debut = Math.max(0, Math.min(milieu - Math.floor(n / 2), lignes.length - n));
  return lignes.slice(debut, debut + n);
}

/** Compétitions classées de ces favoris : celles où ils jouent, avec les favoris concernés. */
function competitionsClassees(ids) {
  const trouvees = new Map();
  const ajouter = (comp, id) => { if (!trouvees.has(comp)) trouvees.set(comp, new Set()); trouvees.get(comp).add(id); };
  for (const id of ids) {
    if (id.startsWith('comp:')) { ajouter(id.slice(5), id); continue; }
    const sport = sportDuSuivi(id);
    if (equipeParId(id) || (estEdf(id) && estEquipe(partiesEdf(id).sport))) {
      for (const e of tousLesEvenements()) if (e.sport === sport && concerne(id, e)) ajouter(e.competition_id, id);
    } else if (!estEdf(id)) {
      // Un athlète : tous les classements de son sport ; ceux où il n'est pas sont écartés à la lecture.
      for (const c of ETAT.index.competitions) if (c.sport === sport && c.classement) ajouter(c.id, id);
    }
  }
  return [...trouvees].map(([comp, qui]) => ({ c: competition(comp), qui: [...qui] })).filter(({ c }) => c && c.classement);
}

function carte(ctx, c, d, t, qui) {
  const plusieurs = d.tableaux.length > 1;
  const lignes = fenetre(t.lignes, (l) => estSuivie(c, l, qui));
  return h('section', { class: 'carte-classement' }, [
    h('h2', { class: 'titre-3', texte: plusieurs ? `${c.nom} · ${t.titre}` : c.nom }),
    fraicheur(d),
    tableau(c, lignes, { suivis: ctx.prefs.suivis, court: true }),
    t.lignes.length > lignes.length || plusieurs ? h('a', { href: lienFiche('competition', c.id), class: 'lien-suite', onclick: () => { RUBRIQUE.competition = 'classement'; }, 'aria-label': `Classement complet : ${c.nom}` }, ['Classement complet', icone('suite', 16)]) : null,
  ]);
}

/** Petits classements de ces favoris, en rangée à faire glisser s'il y en a plusieurs ; rien du tout s'il n'y en a aucun. */
export function classementsCourts(ctx, ids) {
  const cartes = [];
  for (const { c, qui } of competitionsClassees(ids)) {
    const d = lire(ctx, c);
    if (d === 'charge' && qui.some((id) => estEquipe(c.sport) || id.startsWith('comp:'))) {  // place réservée : la liste ne saute pas à l'arrivée du classement
      cartes.push(h('section', { class: 'carte-classement carte-attente' }, [h('h2', { class: 'titre-3', texte: c.nom }), h('p', { class: 'aide', texte: 'Chargement du classement…' })]));
    }
    if (typeof d === 'string') continue;
    const suiviComp = qui.includes('comp:' + c.id);
    const avecMoi = d.tableaux.filter((t) => t.lignes.some((l) => estSuivie(c, l, qui)));
    // Une compétition suivie sans équipe à moi : son premier tableau (les 5 premiers).
    const montres = avecMoi.length ? avecMoi : suiviComp ? d.tableaux.slice(0, 1) : [];
    for (const t of montres) cartes.push(carte(ctx, c, d, t, qui));
  }
  if (!cartes.length) return null;
  if (cartes.length === 1) return h('div', { class: 'classements-courts' }, cartes);
  const cle = ids === ctx.prefs.suivis ? 'tous' : ids.join();
  if (RANGEE.cle !== cle) Object.assign(RANGEE, { cle, defilement: 0 });
  const rangee = h('div', { class: 'classements-courts plusieurs', role: 'group', 'aria-label': 'Classements', tabindex: '0', onscroll: () => { RANGEE.defilement = rangee.scrollLeft; } }, cartes);
  requestAnimationFrame(() => { rangee.scrollLeft = RANGEE.defilement; });
  return rangee;
}
