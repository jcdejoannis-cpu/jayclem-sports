// La recherche unique de « Mes favoris » : équipe, équipe de France, athlète ou compétition, et quelques idées à ajouter.
// Tout se passe sur le téléphone, dans les listes déjà connues : rien de ce qui est tapé n'est envoyé.
import { nomPays } from '../pays.js';
import { ETAT, nomSport, nomLongSport, nomEdf, estEquipe, cherche, GENRE_EDF, LIBELLE_CATEGORIE_ATHLETE, NOM_LIEN_CLUB,
  athletesDuSport, sportsAvecAthletes, clubsSansCalendrier } from '../modele.js';

export const MAX_SAISIE = 40;
export const MAX_RESULTATS = 40;
const MAX_IDEES = 5;   // quand on a déjà des favoris
const IDEES_FRANCE = ['edf-foot-h', 'edf-rugby-h', 'edf-hand-h', 'edf-hand-f', 'edf-biathlon-f'];
const IDEES_COMPETITIONS = ['ligue1', 'top14', 'f1', 'motogp'];

const detail = (...morceaux) => morceaux.filter(Boolean).join(' · ');
const uneEquipe = (e) => ({ id: e.id, nom: e.nom, detail: detail(nomSport(e.sport), e.genre === 'femmes' ? 'Femmes' : null, e.ville) });
const uneEdf = (e) => ({ id: e.id, nom: nomEdf(e.id), detail: detail(nomLongSport(e.sport), e.genre === 'm' ? 'Pilotes' : GENRE_EDF[e.genre], estEquipe(e.sport) ? null : 'tous les Français') });
const uneCompetition = (c) => ({ id: 'comp:' + c.id, nom: c.nom, detail: detail(nomSport(c.sport), c.genre === 'femmes' ? 'Femmes' : null, 'Compétition') });
const unAthlete = (a) => ({ id: a.id, nom: a.nom, detail: detail(nomSport(a.sport), nomPays(a.nation), a.categorie === 'junior' ? LIBELLE_CATEGORIE_ATHLETE.junior : null) });
/** Club local sans calendrier publié : pas de cœur, seulement un lien vers ses actualités. */
const unClub = (c) => ({ sport: c.sport, nom: c.nom, detail: detail(nomSport(c.sport), c.ville, 'calendrier pas disponible'), actus: { url: c.liens[0].url, titre: `${NOM_LIEN_CLUB[c.liens[0].type] || 'Page du club'} de ${c.nom} (nouvel onglet)` } });

/** Quelques idées qui ne sont pas encore dans mes favoris. */
export function idees(suivis) {
  const { equipesDeFrance, competitions } = ETAT.index;
  const trouver = (ids, liste) => ids.map((id) => liste.find((x) => x.id === id)).filter(Boolean);
  const libres = [...trouver(IDEES_FRANCE, equipesDeFrance).map(uneEdf), ...trouver(IDEES_COMPETITIONS, competitions).map(uneCompetition)].filter((x) => !suivis.includes(x.id));
  return suivis.length ? libres.slice(0, MAX_IDEES) : libres;
}

/** Le nom d'abord (le début, puis n'importe où), ensuite la ville ou le sport ; les athlètes après les équipes et les compétitions. */
export function chercher(q) {
  const connu = (s) => ETAT.index.sports.some((x) => x.id === s);
  const tous = [
    ...ETAT.index.equipesDeFrance.filter((e) => connu(e.sport)).map((e) => ({ ...uneEdf(e), texte: `${nomEdf(e.id)} équipe de France ${nomLongSport(e.sport)} ${GENRE_EDF[e.genre] || ''}` })),
    ...ETAT.index.competitions.filter((c) => connu(c.sport)).map((c) => ({ ...uneCompetition(c), texte: `${c.nom} ${nomLongSport(c.sport)} ${c.genre === 'femmes' ? 'femmes' : ''}` })),
    ...ETAT.index.equipes.map((e) => ({ ...uneEquipe(e), texte: `${e.nom} ${e.ville || ''} ${nomLongSport(e.sport)} ${e.genre === 'femmes' ? 'femmes' : ''}` })),
    ...clubsSansCalendrier().map((c) => ({ ...unClub(c), texte: `${c.nom} ${c.ville} ${nomLongSport(c.sport)}` })),
    ...sportsAvecAthletes().flatMap((s) => athletesDuSport(s.id)).map((a) => ({ ...unAthlete(a), texte: `${a.nom} ${nomPays(a.nation)} ${nomLongSport(a.sport)} ${a.categorie === 'junior' ? 'junior' : ''}`, athlete: true })),
  ];
  const rang = (x) => (x.athlete ? 3 : 0) + (cherche(q, x.nom.slice(0, q.length)) ? 0 : cherche(q, x.nom) ? 1 : 2);
  return tous.filter((x) => cherche(q, x.texte)).map((x) => [rang(x), x]).sort((a, b) => a[0] - b[0]).slice(0, MAX_RESULTATS).map(([, x]) => x);
}
