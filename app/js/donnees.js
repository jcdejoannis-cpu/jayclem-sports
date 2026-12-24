// Chargement des données publiées par le collecteur (app/data). Seuls les fichiers des sports
// affichés sont téléchargés ; le service worker les garde pour le mode hors ligne.
const cache = new Map();

async function json(chemin) {
  if (!/^[a-z0-9_/-]+\.json$/.test(chemin)) throw new Error('chemin refusé');
  if (!cache.has(chemin)) {
    cache.set(chemin, fetch('data/' + chemin, { credentials: 'omit' }).then((r) => {
      if (!r.ok) throw new Error(`${chemin} : ${r.status}`);
      return r.json();
    }).catch((e) => { cache.delete(chemin); throw e; }));
  }
  return cache.get(chemin);
}

const tableau = (v) => (Array.isArray(v) ? v : []);

export async function chargerIndex() {
  const index = await json('index.json');
  return {
    genereLe: typeof index.genere_le === 'string' ? index.genere_le : null,
    agenda: Number.isInteger(index.agenda),  // fichiers « Ajouter à mon agenda » publiés (absent d'anciennes données en cache)
    agendaEquipes: Number.isInteger(index.agenda_equipes),  // calendriers « Suivre dans mon calendrier » publiés
    sports: tableau(index.sports).filter((s) => s && s.phase === 1 && typeof s.id === 'string'),
    familles: tableau(index.familles).filter((f) => f && typeof f.id === 'string' && typeof f.nom === 'string' && typeof f.icone === 'string'),
    competitions: tableau(index.competitions),
    equipes: tableau(index.equipes),
    equipesDeFrance: tableau(index.equipes_de_france),
    athletes: tableau(index.athletes),
    clubs: tableau(index.clubs).filter((c) => c && typeof c.nom === 'string' && typeof c.sport === 'string' && typeof c.ville === 'string')
      .map((c) => ({ ...c, equipes: tableau(c.equipes).filter((e) => typeof e === 'string'), liens: tableau(c.liens).filter((l) => l && typeof l.type === 'string' && typeof l.url === 'string') })),
    sources: tableau(index.sources),
  };
}

/** Événements d'un sport (matchs ou épreuves). En cas d'échec : liste vide + signalement. */
export async function chargerSport(sport) {
  if (!sport.fichier) return { evenements: [], analyses: [] };
  const [d, a] = await Promise.all([
    json(sport.fichier),
    sport.analyses ? json(sport.analyses).catch(() => ({ analyses: [] })) : Promise.resolve({ analyses: [] }),
  ]);
  return { evenements: tableau(d.evenements), analyses: tableau(a.analyses) };
}

const texteCourt = (v, max = 80) => (typeof v === 'string' && v.length <= max ? v : null);
const nombre = (v, max) => (typeof v === 'number' && v >= 0 && v <= max ? v : null);
/** Classement d'une compétition ; chaque ligne est contrôlée, une ligne sans rang, sans nom ou sans points est écartée. */
export async function chargerClassement(chemin) {
  const d = await json(chemin);
  return {
    collecteLe: /^\d{4}-\d{2}-\d{2}T[\d:]{8}Z$/.test(d.collecte_le || '') ? d.collecte_le : null,
    enRetard: d.en_retard === true,
    tableaux: tableau(d.tableaux).slice(0, 12).filter(Boolean).map((t) => ({
      titre: texteCourt(t.titre) || 'Classement',
      lignes: tableau(t.lignes).slice(0, 60).filter(Boolean).map((l) => ({ rang: nombre(l.rang, 300), nom: texteCourt(l.nom), points: nombre(l.points, 5000),
        equipe: texteCourt(l.equipe), nation: /^[A-Z]{3}$/.test(l.nation || '') ? l.nation : null, joues: nombre(l.joues, 300) }))
        .filter((l) => l.rang !== null && l.nom && l.points !== null),
    })).filter((t) => t.lignes.length),
  };
}

const CATEGORIES = new Set(['senior', 'junior']);
const NIVEAUX = new Set(['international', 'national']);
const GENRES = new Set(['hommes', 'femmes']);

/** Athlètes des listes officielles d'un sport (fichier athletes/<sport>.json, chargé à la demande). */
export async function chargerAthletes(sport) {
  if (!sport || typeof sport.athletes !== 'string') return [];
  const d = await json(sport.athletes);
  return tableau(d.athletes).filter((a) => a && typeof a.id === 'string' && /^[a-z0-9_.:-]{1,64}$/.test(a.id)
    && typeof a.nom === 'string' && a.nom.length <= 80 && a.sport === sport.id && /^[A-Z]{3}$/.test(a.nation)
    && GENRES.has(a.genre) && CATEGORIES.has(a.categorie) && NIVEAUX.has(a.niveau))
    .map((a) => ({ id: a.id, nom: a.nom, sport: a.sport, nation: a.nation, genre: a.genre, categorie: a.categorie,
      niveau: a.niveau, disciplines: tableau(a.disciplines).filter((x) => typeof x === 'string').slice(0, 8) }));
}
