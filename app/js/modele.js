// Le « modèle » : données chargées + préférences, et tout ce qu'on en déduit (sans affichage).
import { slug, sansAccents, cleJour, date } from './outils.js';
import { chargerAthletes } from './donnees.js';

export const ETAT = {
  index: null,          // sommaire (chargerIndex)
  prefs: null,          // préférences du téléphone
  parSport: new Map(),  // sport -> { evenements, analyses }
  athletes: new Map(),  // sport -> athlètes des listes officielles (chargés à la demande)
  enErreur: new Set(),  // sports dont le fichier n'a pas pu être chargé
  maintenant: new Date(),
};

export const GENRE_EDF = { h: 'Hommes', f: 'Femmes', m: 'Pilotes français' };
const GENRE_CODE = { hommes: 'h', femmes: 'f', mixte: 'm' };
const NOMS_LONGS = { f1: 'Formule 1', rallye: 'Rallye WRC' };

export const sport = (id) => ETAT.index.sports.find((s) => s.id === id);
export const nomSport = (id) => (sport(id) || {}).nom || id;
/** Nom court pour les boutons (« Hockey » plutôt que « Hockey sur glace »). */
export const nomCourtSport = (id) => ({ hockey: 'Hockey', f1: 'F1', rallye: 'Rallye', moto: 'MotoGP', cyclisme_route: 'Vélo route' }[id] || nomSport(id));
export const nomLongSport = (id) => NOMS_LONGS[id] || nomSport(id);
/** Familles de sports (une puce chacune dans les filtres). Une sélection de filtre vaut « fam:<id> » pour une famille entière. */
export const familles = () => (Array.isArray(ETAT.index.familles) ? ETAT.index.familles : []);
export const familleDe = (idSport) => (sport(idSport) || {}).famille || null;
/** Sport « représentatif » d'une sélection de filtre : le sport lui-même, ou le premier d'une famille (même type dans toute la famille). */
export const sportRef = (sel) => (typeof sel === 'string' && sel.startsWith('fam:')
  ? (ETAT.index.sports.find((s) => s.famille === sel.slice(4)) || {}).id : sel);
export const estEquipe = (id) => (sport(sportRef(id)) || {}).type === 'equipe';
export const competition = (id) => ETAT.index.competitions.find((c) => c.id === id);

/** « Rouen – Gap », ou « Slalom femmes, Courchevel » (sans répéter la ville quand le nom la contient : « Manche 4 – Antwerpen »). */
export const nomEvenement = (e) => (e.type === 'match' ? `${e.domicile} – ${e.exterieur}` : e.ville && !e.nom.includes(e.ville) ? `${e.nom}, ${e.ville}` : e.nom);

export function tousLesEvenements() {
  const tout = [];
  for (const d of ETAT.parSport.values()) tout.push(...d.evenements);
  return tout.sort((a, b) => (a.debut < b.debut ? -1 : 1));
}
export const toutesLesAnalyses = () => [...ETAT.parSport.values()].flatMap((d) => d.analyses);

// ---- Identifiants de suivi ----
//   équipe : <sport>:<slug>   athlète : <sport>:<slug> (athlete)   équipe de France : edf-<sport>-<h|f|m>
//   compétition : comp:<id>
//   Une équipe féminine finit par « -f » (« foot:marseille-f ») : l'OM et l'OM féminin sont deux suivis différents.
//   Même règle que collector/build.py id_equipe(). Un athlète n'a jamais ce suffixe (idAthlete).
export const idEquipe = (sportId, nom, genre) => `${sportId}:${slug(nom)}${genre === 'femmes' ? '-f' : ''}`;
export const idAthlete = (sportId, nom) => `${sportId}:${slug(nom)}`;
export const estEdf = (id) => /^edf-[a-z_]+-[hfm]$/.test(id);
export function partiesEdf(id) { const [, s, g] = id.split('-'); return { sport: s, g }; }

export function nomEdf(id) {
  const { sport: s, g } = partiesEdf(id);
  const special = { 'rugby-h': 'XV de France', 'rugby-f': 'XV de France féminin', 'foot-h': 'Équipe de France de football',
    'foot-f': 'Équipe de France féminine de football', 'f1-m': 'Pilotes français de F1', 'rallye-m': 'Pilotes français en WRC',
    'moto-m': 'Pilotes français en MotoGP', 'motocross-m': 'Pilotes français en motocross' };
  if (special[`${s}-${g}`]) return special[`${s}-${g}`];
  const nom = nomSport(s).toLowerCase().replace(/^vtt$/, 'VTT');
  return `Équipe de France de ${nom}${g === 'f' ? ' féminine' : g === 'h' ? ' masculine' : ''}`;
}

export function equipeParId(id) {
  const e = ETAT.index.equipes.find((x) => x.id === id);
  if (e) return e;
  // équipe vue seulement dans les événements chargés
  const [s] = id.split(':');
  for (const ev of tousLesEvenements()) {
    if (ev.type === 'match' && ev.sport === s) {
      for (const [nom, ville] of [[ev.domicile, ev.ville_domicile], [ev.exterieur, ev.ville_exterieur]]) {
        if (idEquipe(s, nom, ev.genre) === id) return { id, nom, sport: s, ville, genre: ev.genre };
      }
    }
  }
  return null;
}
export function athleteParId(id) {
  const liste = ETAT.athletes.get(String(id).split(':')[0]);
  const officiel = liste ? liste.find((x) => x.id === id) : null;
  return officiel || ETAT.index.athletes.find((x) => x.id === id) || null;
}

/** Athlètes connus d'un sport : listes officielles + ceux des résultats publiés (sans doublon). */
export function athletesDuSport(sportId) {
  const officiels = ETAT.athletes.get(sportId) || [];
  const ids = new Set(officiels.map((a) => a.id));
  return officiels.concat(ETAT.index.athletes.filter((a) => a.sport === sportId && !ids.has(a.id)));
}

/** Charge (une fois) la liste officielle des athlètes d'un sport. Sans réseau : on garde ceux des résultats. */
export async function assurerAthletes(sportId) {
  if (ETAT.athletes.has(sportId)) return false;
  const s = sport(sportId);
  if (!s || !s.athletes) return false;
  try {
    ETAT.athletes.set(sportId, await chargerAthletes(s));
    return true;
  } catch {
    return false;
  }
}

/** Sports des athlètes suivis (pour charger leurs listes au démarrage). */
export function sportsDesAthletesSuivis(prefs = ETAT.prefs) {
  return [...new Set(prefs.suivis.filter((id) => !estEdf(id) && !id.startsWith('comp:'))
    .map((id) => id.split(':')[0]).filter((x) => (sport(x) || {}).type === 'individuel'))];
}

/** Sports individuels qui ont une liste d'athlètes publiée. */
export const sportsAvecAthletes = () => ETAT.index.sports.filter((s) => s.type === 'individuel' && (s.athletes || ETAT.index.athletes.some((a) => a.sport === s.id)));

export const LIBELLE_CATEGORIE_ATHLETE = { senior: 'Senior', junior: 'Junior' };
export const LIBELLE_NIVEAU = { international: 'Niveau international', national: 'Niveau national' };

export function nomSuivi(id) {
  if (estEdf(id)) return nomEdf(id);
  if (id.startsWith('comp:')) return (competition(id.slice(5)) || {}).nom || id.slice(5);
  return (equipeParId(id) || athleteParId(id) || {}).nom || id.split(':')[1] || id;
}

/** Nom court d'un favori, pour les boutons où l'icône du sport est à côté : « France féminine », « Rapaces de Gap », « F1 ». */
export function nomCourtSuivi(id) {
  if (estEdf(id)) {
    const { sport: s, g } = partiesEdf(id);
    const nom = s === 'rugby' ? 'XV de France' : 'France';
    return g === 'm' ? 'Pilotes français' : nom + (g !== 'f' ? '' : s === 'rugby' ? ' féminin' : ' féminine');
  }
  if (id.startsWith('comp:')) return nomSuivi(id).replace(/^(Championnat du monde|Coupe du monde) (de |d’|d')/, (m) => (m.startsWith('Coupe') ? 'CM ' : ''));
  const eq = equipeParId(id);
  return nomSuivi(id) + (eq && eq.genre === 'femmes' ? ' F' : '');
}

/** Un favori que les données actuelles connaissent (une équipe descendue de Ligue 1, par exemple, ne l'est plus). */
export function suiviConnu(id) {
  if (estEdf(id)) return Boolean(sport(partiesEdf(id).sport));
  if (id.startsWith('comp:')) return Boolean(competition(id.slice(5)));
  return Boolean(equipeParId(id) || athleteParId(id));
}
/** Sport d'un favori. */
export function sportDuSuivi(id) {
  if (estEdf(id)) return partiesEdf(id).sport;
  if (id.startsWith('comp:')) return (competition(id.slice(5)) || {}).sport;
  return id.split(':')[0];
}
/** Fiche d'un favori : { genre: competition | equipe | athlete, id }. */
export function ficheDuSuivi(id) {
  if (id.startsWith('comp:')) return { genre: 'competition', id: id.slice(5) };
  if (estEdf(id)) return { genre: 'equipe', id };
  return { genre: (sport(sportDuSuivi(id)) || {}).type === 'individuel' ? 'athlete' : 'equipe', id };
}

export function genreAthlete(id) {
  const a = athleteParId(id);
  if (!a) return null;
  if (a.genre === 'hommes' || a.genre === 'femmes') return a.genre;
  for (const e of tousLesEvenements()) {
    if (e.type === 'epreuve' && e.sport === a.sport && e.genre !== 'mixte' && personnes(e).some((p) => idAthlete(e.sport, p.nom) === id)) return e.genre;
  }
  return null;
}

/** Toutes les personnes citées dans le résultat d'une épreuve (podium, 30 premiers, Français, leader), sans doublon. */
export function personnes(e) {
  const r = e.resultat;
  if (!r) return [];
  const vus = new Set();
  return [...(r.podium || []), ...(r.classement || []), ...(r.francais || []), ...(r.leader ? [r.leader] : [])]
    .filter((p) => { const cle = `${p.rang}|${p.nom}`; if (vus.has(cle)) return false; vus.add(cle); return true; });
}

/** Les suivis concernés par un événement (pour l'Accueil et le badge « Vous suivez… »). */
export function suivisDe(e, suivis = ETAT.prefs.suivis) {
  const out = [];
  for (const id of suivis) {
    if (concerne(id, e)) out.push(id);
  }
  return out;
}

export function concerne(id, e) {
  if (id.startsWith('comp:')) return e.competition_id === id.slice(5);
  if (estEdf(id)) {
    const { sport: s, g } = partiesEdf(id);
    if (e.sport !== s) return false;
    if (e.type === 'match') return e.edf === id;
    return g === 'm' || GENRE_CODE[e.genre] === g || e.genre === 'mixte';
  }
  const [s] = id.split(':');
  if (e.sport !== s) return false;
  if (e.type === 'match') return idEquipe(s, e.domicile, e.genre) === id || idEquipe(s, e.exterieur, e.genre) === id;
  // athlète : ses résultats, et les prochaines courses de son sport et de son genre
  if (personnes(e).some((p) => idAthlete(s, p.nom) === id)) return true;
  if (e.statut !== 'a_venir' || !athleteParId(id)) return false;
  const g = genreAthlete(id);
  return !g || e.genre === g || e.genre === 'mixte';
}

/** Sports de mes favoris (une équipe de France de rugby, etc.). */
export function sportsDesFavoris() {
  const s = new Set();
  for (const id of ETAT.prefs.suivis) {
    if (estEdf(id)) s.add(partiesEdf(id).sport);
    else if (id.startsWith('comp:')) { const c = competition(id.slice(5)); if (c) s.add(c.sport); }
    else s.add(id.split(':')[0]);
  }
  return [...s].filter((x) => sport(x));
}

// ---- Clubs locaux ----
/** Club local d'une équipe (collector/clubs.yaml), d'après le sport et le nom de l'équipe. */
export function clubDeEquipe(sport, nom) {
  return (ETAT.index.clubs || []).find((c) => c.sport === sport && c.equipes.includes(nom)) || null;
}

/** Clubs locaux dont on n'a pas le calendrier : seulement un lien vers leurs actualités (recherche d'une équipe). */
export const clubsSansCalendrier = () => (ETAT.index.clubs || []).filter((c) => c.liens.length
  && !c.equipes.some((n) => equipeParId(idEquipe(c.sport, n)) || equipeParId(idEquipe(c.sport, n, 'femmes'))));

export const NOM_LIEN_CLUB = { site: 'Site du club', facebook: 'Facebook', instagram: 'Instagram', youtube: 'YouTube', helloasso: 'Page HelloAsso', scorenco: 'Page Score’n’co' };

/** Match amateur : gardé hors des favoris seulement si je le suis (sinon : bouton « Championnats amateurs » des filtres). */
export function amateurUtile(e) {
  return e.type !== 'match' || e.niveau !== 'amateur' || ETAT.prefs.suivis.some((id) => concerne(id, e));
}

// ---- Analyse ----
/** Analyse calculée par le collecteur pour une équipe (forme, phrase…). */
export function analyseEquipe(sportId, nom, genre) {
  return toutesLesAnalyses().find((a) => a.sport === sportId && a.equipe === nom && (!genre || a.genre === genre)) || null;
}

/** Analyse d'un athlète, calculée sur le téléphone à partir de ses 3 dernières courses. */
export function analyseAthlete(id) {
  const courses = tousLesEvenements().filter((e) => e.type === 'epreuve' && e.statut === 'termine')
    .map((e) => ({ e, p: personnes(e).find((p) => idAthlete(e.sport, p.nom) === id) }))
    .filter((x) => x.p).slice(-3);
  if (!courses.length) return null;
  const rangs = courses.map((x) => x.p.rang);
  const tendance = rangs.length < 2 ? 'stable' : rangs[rangs.length - 1] < rangs[0] ? 'en progrès' : rangs[rangs.length - 1] > rangs[0] ? 'en baisse' : 'stable';
  const places = rangs.map(rang).join(', ');
  const victoires = rangs.filter((r) => r === 1).length;
  const podiums = rangs.filter((r) => r <= 3).length;
  let phrase = `${places} : ${tendance}`;
  if (victoires) phrase += `, ${victoires > 1 ? victoires + ' victoires' : '1 victoire'}`;
  else if (podiums) phrase += `, ${podiums > 1 ? podiums + ' podiums' : '1 podium'}`;
  return { rangs, phrase: phrase + '.', courses };
}

export const rang = (n) => (n === 1 ? '1er' : `${n}e`);

export function formeTexte(forme) {
  const mots = { V: 'victoire', N: 'nul', D: 'défaite' };
  return 'Forme, du plus ancien au plus récent : ' + forme.map((x) => mots[x]).join(', ');
}

// ---- Libellés d'épreuves ----
const DISCIPLINES = {
  route: 'Route', cyclocross: 'Cyclocross', slalom: 'Slalom', geant: 'Slalom géant', super_g: 'Super-G', descente: 'Descente',
  combine: 'Combiné', parallele: 'Parallèle', alpin: 'Ski alpin', biathlon_sprint: 'Biathlon, sprint',
  biathlon_poursuite: 'Biathlon, poursuite', biathlon_individuel: 'Biathlon, individuel', biathlon_individuel_court: 'Biathlon, individuel court',
  biathlon_mass_start: 'Biathlon, mass start', biathlon_relais: 'Biathlon, relais', biathlon_relais_mixte: 'Biathlon, relais mixte',
  biathlon_simple_mixte: 'Biathlon, relais simple mixte', biathlon: 'Biathlon', bassin: 'Bassin', eau_libre: 'Eau libre',
  grand_prix: 'Grand Prix', rallye: 'Rallye', motogp: 'MotoGP', moto2: 'Moto2', moto3: 'Moto3',
  mxgp: 'MXGP', mx2: 'MX2', elite_mx1: 'Élite MX1', elite_mx2: 'Élite MX2',
  fond: 'Ski de fond', saut: 'Saut à ski', combine_nordique: 'Combiné nordique', xco: 'Cross-country (XCO)', xcc: 'Short track (XCC)',
};
const CATEGORIES = { worldtour: 'WorldTour', monument: 'Monument', grand_tour: 'Grand Tour', coupe_du_monde: 'Coupe du monde',
  mondiaux: 'Mondiaux', europe: "Championnats d'Europe", jo: 'Jeux olympiques', championnat: 'Championnat du monde',
  championnat_france: 'Championnat de France' };
// Ce que contient une épreuve : séances (F1, MotoGP), manches (motocross) ou étapes (cyclisme).
export const motEtapes = (sport) => ({ f1: 'séances', moto: 'séances', motocross: 'manches' }[sport] || 'étapes');
export const libelleDiscipline = (d) => DISCIPLINES[d] || '';
export const libelleCategorie = (c) => CATEGORIES[c] || '';

export function aujourdhui(e) { return cleJour(date(e.debut)) === cleJour(ETAT.maintenant); }
export function estAVenir(e) {
  if (e.statut === 'termine' || e.statut === 'annule') return false;
  const fin = date(e.fin || e.debut);
  return fin >= ETAT.maintenant || cleJour(fin) === cleJour(ETAT.maintenant);
}
/** Jour où montrer un événement : une épreuve déjà commencée (Tour de France en cours) est montrée aujourd'hui. */
export function jourAffiche(e) {
  const d = date(e.debut);
  return d < ETAT.maintenant && estAVenir(e) ? ETAT.maintenant : d;
}
export const estResultat = (e) => e.statut === 'termine';

/** Résultat trop ancien pour parler de « forme » (source qui ne publie plus) : « Dernier résultat connu le 22 septembre. » */
const F_JOUR_LONG = new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', day: 'numeric', month: 'long' });
export const JOURS_ANCIEN = 30;
export function noteAncienne(e) {
  if (!e || ETAT.maintenant - date(e.debut) < JOURS_ANCIEN * 864e5) return null;
  return `Dernier résultat connu le ${F_JOUR_LONG.format(date(e.debut))}.`;
}

/** Recherche tolérante : sans accents, tirets ni apostrophes, mots dans n'importe quel ordre (« marchand leon »). */
export function cherche(texte, cible) {
  const simple = (s) => sansAccents(s).toLowerCase().replace(/[-'’.]/g, ' ');
  const c = simple(cible);
  return simple(texte).split(/\s+/).every((mot) => c.includes(mot));
}
