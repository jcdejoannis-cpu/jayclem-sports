// Fiches : compétition (calendrier, résultats, classement), équipe, équipe de France, athlète, épreuve.
import { nomPays } from '../pays.js';
import { h, icone, lienExterne, date, heure, sansHeure, jourCourt, plageDates, cleJour } from '../outils.js';
import { chargerClassement } from '../donnees.js';
import {
  ETAT, tousLesEvenements, estAVenir, estResultat, competition, nomSport, nomLongSport, estEquipe, estEdf, partiesEdf, nomEdf,
  equipeParId, athleteParId, LIBELLE_CATEGORIE_ATHLETE, LIBELLE_NIVEAU, clubDeEquipe, NOM_LIEN_CLUB, analyseEquipe, analyseAthlete, concerne, personnes, idAthlete, noteAncienne, rang, libelleDiscipline, libelleCategorie, motEtapes, GENRE_EDF,
} from '../modele.js';
import { ACTIONS, chaines, podium, tuilesForme, tuilesPlaces, titre2, vide, segment, boutonFavori, boutonCalendrierEquipe, coeur, lienAgenda, lienFiche, ligneEvenement, ligneScore, ligneEpreuveResultat } from '../composants.js';

const ONGLET = { competition: 'calendrier' };
const classements = new Map(); // chemin -> données | 'erreur' | 'charge'
const NOM_ONGLET = { accueil: 'Accueil', agenda: 'Agenda', resultats: 'Résultats', suivis: 'Mes favoris' };

function tete(surTitre, titre, sous, extra) {
  return h('div', { class: 'fiche-tete' }, [
    surTitre ? h('p', { class: 'sur-titre', texte: surTitre }) : null,
    h('h1', { class: 'titre-1', texte: titre }),
    sous ? h('p', { class: 'fiche-sous', texte: sous }) : null,
    extra || null,
  ]);
}

function ligneCompacte(e, texte, detail, lien) {
  const d = date(e.debut);
  const boite = e.type === 'epreuve' && e.fin ? plageDates(e.debut, e.fin, ETAT.maintenant) : jourCourt(d, ETAT.maintenant);
  const auj = cleJour(d) === cleJour(ETAT.maintenant);
  return h('li', { class: 'compacte' }, [
    h('div', { class: 'ligne-gauche' }, [h('span', { class: 'case case-petite' + (auj ? ' case-auj' : ''), texte: boite }), lienAgenda(e)]),
    h('span', { class: 'compacte-corps' }, [
      lien ? h('a', { href: lien, class: 'compacte-titre', texte }) : h('span', { class: 'compacte-titre', texte }),
      h('span', { class: 'compacte-detail', texte: detail }),
    ]),
  ]);
}

const tvTexte = (e) => (e.tv || []).map((c) => c.chaine).join(', ');
const heureOuRien = (e) => (sansHeure(e.debut) || (e.fin && cleJour(date(e.fin)) !== cleJour(date(e.debut))) ? '' : heure(date(e.debut)) + ' · ');

function blocAnalyse(titreTxt, tuiles, phrase) {
  return h('section', { class: 'carte-forme grande' }, [
    h('div', { class: 'carte-forme-tete' }, [h('h2', { class: 'titre-3', texte: titreTxt }), tuiles]),
    h('p', { class: 'carte-forme-phrase', texte: phrase }),
  ]);
}

// Nombre de lignes montrées, par fiche : « Voir plus de résultats » (ou de matchs) en ajoute autant.
const nbResultats = new Map();
const PAS_COMPETITION = 20;
function plusDeResultats(ctx, id, total, pas = 10, texte = 'Voir plus de résultats') {
  const n = nbResultats.get(id) || pas;
  return total > n ? h('button', { type: 'button', class: 'bouton-plus', texte, onclick: () => { nbResultats.set(id, n + pas); ctx.rendre(); } }) : null;
}

/** Liens vers les classements des compétitions où joue cette équipe. */
function liensClassements(evts) {
  const comps = [...new Set(evts.map((e) => e.competition_id))].map(competition).filter((c) => c && c.classement);
  return comps.length ? h('div', { class: 'liens-favori' }, comps.map((c) => h('a', { href: lienFiche('competition', c.id), class: 'lien-suite',
    onclick: () => { ONGLET.competition = 'classement'; } }, [`Classement : ${c.nom}`, icone('suite', 16)]))) : null;
}

/** « Partager » : la fenêtre de partage du téléphone, sinon l'adresse est copiée. Seule l'adresse de la fiche est partagée. */
async function partagerFiche(hash) {
  const url = location.origin + location.pathname + hash;
  try {
    if (navigator.share) { await navigator.share({ title: document.title, url }); return; }
    await navigator.clipboard.writeText(url);
    ACTIONS.annoncer('Adresse copiée : vous pouvez la coller dans un message.');
  } catch (e) {
    if (e.name !== 'AbortError') ACTIONS.annoncer('Partage impossible sur cet appareil.');
  }
}
const partage = (hash) => h('div', { class: 'ajouts' }, h('button', { type: 'button', class: 'bouton-cadre', onclick: () => partagerFiche(hash), texte: 'Partager cette fiche' }));

// ---------------------------------------------------------------- compétition
function ficheCompetition(ctx, id) {
  const c = competition(id);
  if (!c) return null;
  const evts = tousLesEvenements().filter((e) => e.competition_id === id);
  const onglet = ONGLET.competition;
  const choisir = (o) => { ONGLET.competition = o; ctx.rendre(); };
  let corps;
  if (onglet === 'calendrier') {
    const a = evts.filter(estAVenir);
    corps = a.length ? h('div', {}, [h('ul', { class: 'lignes' }, a.slice(0, nbResultats.get('cal:' + id) || PAS_COMPETITION).map((e) => ligneEvenement(e, { caseJour: true }))),
      plusDeResultats(ctx, 'cal:' + id, a.length, PAS_COMPETITION, 'Voir la suite du calendrier')]) : vide('Pas de date à venir publiée.');
  } else if (onglet === 'resultats') {
    const r = evts.filter(estResultat).reverse();
    corps = r.length ? h('div', {}, [h('ul', { class: 'lignes' }, r.slice(0, nbResultats.get('res:' + id) || PAS_COMPETITION).map((e) => (e.type === 'match' ? ligneScore(e) : ligneEpreuveResultat(e)))),
      plusDeResultats(ctx, 'res:' + id, r.length, PAS_COMPETITION)]) : vide('Pas encore de résultat.');
  } else {
    corps = blocClassement(ctx, c);
  }
  const genre = c.genre === 'femmes' ? 'Femmes' : c.genre === 'hommes' ? 'Hommes' : '';
  return {
    titreDoc: c.nom,
    tete: tete([nomLongSport(c.sport), genre].filter(Boolean).join(' · '), c.nom, null,
      segment('Rubrique de la fiche', [{ id: 'calendrier', label: 'Calendrier' }, { id: 'resultats', label: 'Résultats' }, { id: 'classement', label: 'Classement' }], onglet, choisir, 'segment-large')),
    action: boutonFavori('comp:' + id),
    contenu: h('div', {}, [corps, partage('#competition-' + id)]),
  };
}

function blocClassement(ctx, c) {
  if (!c.classement) return vide('Le classement de cette compétition n’est pas encore publié par nos sources.');
  const etat = classements.get(c.classement);
  if (!etat) {
    classements.set(c.classement, 'charge');
    chargerClassement(c.classement).then((d) => { classements.set(c.classement, d); ctx.rendre(); })
      .catch(() => { classements.set(c.classement, 'erreur'); ctx.rendre(); });
    return vide('Chargement du classement…');
  }
  if (etat === 'charge') return vide('Chargement du classement…');
  if (etat === 'erreur' || !Array.isArray(etat.tableaux)) return vide('Classement indisponible pour le moment.');
  return h('div', {}, etat.tableaux.map((t) => h('section', { class: 'classement' }, [
    h('h2', { class: 'titre-3', texte: t.titre }),
    h('table', { class: 'tableau' }, [
      h('thead', {}, h('tr', {}, [h('th', { scope: 'col', texte: 'Pos.' }), h('th', { scope: 'col', texte: estEquipe(c.sport) ? 'Équipe' : 'Nom' }), h('th', { scope: 'col', class: 'nombre', texte: 'Pts' })])),
      h('tbody', {}, (t.lignes || []).map((l) => h('tr', { class: l.nation === 'FRA' ? 'fr' : '' }, [
        h('td', { class: 'pos', texte: l.rang }),
        h('td', {}, [h('span', { class: 'tableau-nom', texte: l.nom }), l.nation || l.equipe ? h('span', { class: 'tableau-detail', texte: [l.nation, l.equipe].filter(Boolean).join(' · ') }) : null]),
        h('td', { class: 'nombre', texte: l.points }),
      ]))),
    ]),
  ])));
}

// ---------------------------------------------------------------- équipe (club)
function ficheEquipe(ctx, id) {
  if (estEdf(id)) return ficheEdf(ctx, id);
  const eq = equipeParId(id);
  if (!eq) return null;
  const evts = tousLesEvenements().filter((e) => concerne(id, e));
  const a = analyseEquipe(eq.sport, eq.nom, eq.genre);
  const prochains = evts.filter(estAVenir).slice(0, 12);
  const resultats = evts.filter(estResultat).reverse();
  const derniers = resultats.slice(0, nbResultats.get(id) || 10);
  const comps = [...new Set(evts.map((e) => e.competition))].join(', ');
  return {
    titreDoc: eq.nom,
    tete: tete([nomLongSport(eq.sport), eq.ville].filter(Boolean).join(' · '), eq.nom, [comps, eq.genre === 'femmes' ? 'Femmes' : null].filter(Boolean).join(' · ')),
    action: boutonFavori(id),
    contenu: h('div', {}, [
      a ? blocAnalyse('Les 3 derniers matchs', tuilesForme(a.forme), [a.phrase, noteAncienne(derniers[0])].filter(Boolean).join(' ')) : null,
      titre2('Prochains matchs'),
      prochains.length ? boutonCalendrierEquipe(id, eq.nom + (eq.genre === 'femmes' ? ' (femmes)' : '')) : null,
      prochains.length ? h('ul', { class: 'compactes' }, prochains.map((e) => ligneCompacte(e, `${e.domicile} – ${e.exterieur}`,
        `${heureOuRien(e)}${e.competition} · ${e.domicile === eq.nom ? 'Domicile' : 'Extérieur'}${tvTexte(e) ? ' · ' + tvTexte(e) : ''}`))) : vide('Pas de match à venir publié.'),
      derniers.length ? titre2('Derniers résultats') : null,
      derniers.length ? h('ul', { class: 'lignes' }, derniers.map((e) => ligneScore(e))) : null,
      plusDeResultats(ctx, id, resultats.length),
      liensClassements(evts),
      blocClub(clubDeEquipe(eq.sport, eq.nom)),
      partage('#equipe-' + id),
    ]),
  };
}

/** « Voir les actus du club » : liens vers les pages officielles du club (l'appli ne les lit pas). */
export function blocClub(club) {
  if (!club) return null;
  const liens = club.liens.map((l) => lienExterne(l.url, NOM_LIEN_CLUB[l.type] || 'Page du club', 'puce-ajout lien-club',
    `${NOM_LIEN_CLUB[l.type] || 'Page du club'} de ${club.nom} (nouvel onglet)`)).filter(Boolean);
  return h('section', { class: 'bloc-club' }, [
    titre2('Voir les actus du club'),
    liens.length ? h('div', { class: 'ajouts' }, liens) : h('p', { class: 'aide', texte: 'Pas encore de lien vérifié pour ce club.' }),
  ]);
}

// ---------------------------------------------------------------- équipe de France
function ficheEdf(ctx, id) {
  const { sport, g } = partiesEdf(id);
  if (!ETAT.index.sports.some((s) => s.id === sport)) return null;
  const evts = tousLesEvenements().filter((e) => concerne(id, e));
  const individuel = !estEquipe(sport);
  const a = individuel ? null : analyseEquipe(sport, 'France', g === 'f' ? 'femmes' : 'hommes');
  const prochains = evts.filter(estAVenir).slice(0, 12);
  const resultats = evts.filter((e) => estResultat(e) && (!individuel || (e.resultat && e.resultat.francais && e.resultat.francais.length))).reverse();
  const montres = resultats.slice(0, nbResultats.get(id) || 10);
  const resultatsFr = individuel ? montres : [];
  const derniers = individuel ? [] : montres;
  return {
    titreDoc: nomEdf(id),
    tete: tete(nomLongSport(sport) + ' · Équipe de France', nomEdf(id), g === 'm' ? 'Tous les pilotes français engagés' : GENRE_EDF[g] + (individuel ? ' · tous les Français engagés' : '')),
    action: boutonFavori(id),
    contenu: h('div', {}, [
      a ? blocAnalyse('Les 3 derniers matchs', tuilesForme(a.forme), a.phrase) : null,
      titre2(individuel ? 'Prochaines courses' : 'Prochains matchs'),
      !individuel && prochains.length ? boutonCalendrierEquipe(id, nomEdf(id)) : null,
      prochains.length ? h('ul', { class: 'compactes' }, prochains.map((e) => (e.type === 'match'
        ? ligneCompacte(e, `${e.domicile} – ${e.exterieur}`, `${heureOuRien(e)}${e.competition}${tvTexte(e) ? ' · ' + tvTexte(e) : ''}`)
        : ligneCompacte(e, nomEtVille(e), `${heureOuRien(e)}${e.competition}${tvTexte(e) ? ' · ' + tvTexte(e) : ''}`, lienFiche('epreuve', e.id)))))
        : vide('Pas encore de date publiée. Le calendrier apparaîtra dès sa publication.'),
      resultatsFr.length ? titre2('Les Français dans les derniers résultats') : null,
      resultatsFr.length ? h('ul', { class: 'compactes' }, resultatsFr.map((e) => ligneCompacte(e, nomEtVille(e),
        'Français : ' + e.resultat.francais.map((p) => `${rang(p.rang)} ${p.nom}`).join(', '), lienFiche('epreuve', e.id)))) : null,
      derniers.length ? titre2('Derniers résultats') : null,
      derniers.length ? h('ul', { class: 'lignes' }, derniers.map((e) => ligneScore(e))) : null,
      plusDeResultats(ctx, id, resultats.length),
      partage('#equipe-' + id),
    ]),
  };
}

/** « Paris-Roubaix, Roubaix », sans répéter la ville quand le nom la contient déjà (« Manche 4 – Antwerpen »). */
const nomEtVille = (e) => (e.ville && !e.nom.includes(e.ville) ? `${e.nom}, ${e.ville}` : e.nom);

// ---------------------------------------------------------------- athlète
function ficheAthlete(ctx, id) {
  const at = athleteParId(id);
  if (!at) return null;
  const a = analyseAthlete(id);
  const evts = tousLesEvenements().filter((e) => concerne(id, e));
  const prochains = evts.filter(estAVenir).slice(0, 10);
  const resultats = evts.filter(estResultat).reverse();
  const courses = resultats.slice(0, nbResultats.get(id) || 10);
  return {
    titreDoc: at.nom,
    tete: tete([nomLongSport(at.sport), nomPays(at.nation)].filter(Boolean).join(' · '), at.nom,
      [LIBELLE_CATEGORIE_ATHLETE[at.categorie], LIBELLE_NIVEAU[at.niveau], (at.disciplines || []).map(libelleDiscipline).filter(Boolean).join(', ')].filter(Boolean).join(' · ') || null),
    action: boutonFavori(id),
    contenu: h('div', {}, [
      a ? blocAnalyse('Les 3 dernières courses', tuilesPlaces(a.rangs), a.phrase) : null,
      titre2('Prochaines courses'),
      prochains.length ? h('ul', { class: 'compactes' }, prochains.map((e) => ligneCompacte(e, nomEtVille(e),
        `${heureOuRien(e)}${e.en_france ? 'En France' : nomPays(e.pays)}${tvTexte(e) ? ' · ' + tvTexte(e) : ''}`, lienFiche('epreuve', e.id)))) : vide('Pas de course à venir publiée.'),
      courses.length ? titre2('Derniers résultats') : null,
      courses.length ? h('ul', { class: 'compactes' }, courses.map((e) => {
        const p = personnes(e).find((x) => idAthlete(e.sport, x.nom) === id);
        return ligneCompacte(e, nomEtVille(e), `${rang(p.rang)}${p.ecart ? ' · ' + p.ecart : ''}`, lienFiche('epreuve', e.id));
      })) : null,
      plusDeResultats(ctx, id, resultats.length),
      h('p', { class: 'note-fiche', texte: at.nation === 'FRA' ? 'Ses résultats apparaissent quand une source publie le classement de la course (30 premiers et tous les Français).'
        : 'Pour un athlète étranger, seules ses places dans les 30 premiers sont connues (quand la source publie le classement).' }),
      partage('#athlete-' + id),
    ]),
  };
}

// ---------------------------------------------------------------- épreuve
/** Les 30 premiers d'une course, puis les Français classés plus loin (s'il y en a). */
function tableauResultat(r, sport) {
  const lignes = (r && r.classement) || [];
  if (lignes.length <= 3) return null;
  const vus = new Set(lignes.map((l) => `${l.rang}|${l.nom}`));
  const autresFr = ((r && r.francais) || []).filter((l) => !vus.has(`${l.rang}|${l.nom}`));
  const ligne = (l) => h('tr', { class: l.nation === 'FRA' ? 'fr' : '' }, [
    h('td', { class: 'pos', texte: l.rang }),
    h('td', {}, [h('span', { class: 'tableau-nom', texte: l.nom }), l.nation ? h('span', { class: 'tableau-detail', texte: l.nation }) : null]),
    h('td', { class: 'temps', texte: l.ecart || '' }),
    h('td', { class: 'cellule-coeur' }, athleteParId(idAthlete(sport, l.nom)) ? coeur(idAthlete(sport, l.nom), l.nom) : null),
  ]);
  return h('section', { class: 'classement' }, [
    h('h2', { class: 'titre-3', texte: `Classement (${lignes.length} premiers)` }),
    h('table', { class: 'tableau' }, [
      h('thead', {}, h('tr', {}, [h('th', { scope: 'col', texte: 'Pos.' }), h('th', { scope: 'col', texte: 'Nom' }), h('th', { scope: 'col', class: 'temps', texte: 'Temps' }), h('td', {})])),
      h('tbody', {}, lignes.map(ligne)),
    ]),
    autresFr.length ? h('h2', { class: 'titre-3', texte: 'Les autres Français' }) : null,
    autresFr.length ? h('table', { class: 'tableau' }, h('tbody', {}, autresFr.map(ligne))) : null,
  ]);
}

function ficheEpreuve(ctx, id) {
  const e = tousLesEvenements().find((x) => x.id === id);
  if (!e) return null;
  const d = date(e.debut);
  const dates = e.fin && cleJour(date(e.fin)) !== cleJour(d)
    ? `Du ${new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', day: 'numeric', month: 'long' }).format(d)} au ${new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', day: 'numeric', month: 'long', year: 'numeric' }).format(date(e.fin))}`
    : new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(d) + (sansHeure(e.debut) ? '' : ' à ' + heure(d));
  const lieu = [[e.ville, nomPays(e.pays)].filter(Boolean).join(', '), e.pays ? (e.en_france ? 'En France' : 'À l’étranger') : ''].filter(Boolean).join(' · ');
  const etapes = e.etapes || [];
  return {
    titreDoc: e.nom,
    tete: tete([nomLongSport(e.sport), ['moto', 'motocross'].includes(e.sport) ? libelleDiscipline(e.discipline) : null, libelleCategorie(e.categorie) || libelleDiscipline(e.discipline)].filter(Boolean).join(' · '), e.nom,
      [dates, lieu].filter(Boolean).join(' · ') + (e.date_confirmee ? '' : ' · date à confirmer')),
    action: boutonFavori('comp:' + e.competition_id),
    contenu: h('div', {}, [
      lienAgenda(e, { court: false }) ? h('div', { class: 'ajouts' }, lienAgenda(e, { court: false })) : null,
      e.resultat ? titre2('Résultat') : null,
      e.resultat ? podium(e.resultat) : null,
      tableauResultat(e.resultat, e.sport),
      etapes.length ? titre2(motEtapes(e.sport) === 'séances' ? `Les ${etapes.length} séances (heure de Paris)` : `Les ${etapes.length} ${motEtapes(e.sport)}`) : null,
      etapes.length ? h('ul', { class: 'compactes' }, etapes.map((s) => {
        const ds = date(s.date);
        return h('li', { class: 'compacte' }, [
          h('span', { class: 'case case-petite' + (s.nom === 'Course' ? ' case-auj' : ''), texte: jourCourt(ds, ETAT.maintenant) }),
          h('span', { class: 'compacte-corps' }, [h('span', { class: 'compacte-titre', texte: s.nom || `Étape ${s.numero}` }),
            h('span', { class: 'compacte-detail', texte: [sansHeure(s.date) ? '' : heure(ds), [s.depart, s.arrivee].filter(Boolean).join(' → '), s.parcours].filter(Boolean).join(' · ') })]),
        ]);
      })) : null,
      titre2('Où regarder'),
      chaines(e.tv),
      h('p', { class: 'meta' }, [h('a', { href: lienFiche('competition', e.competition_id), class: 'lien-comp', texte: e.competition })]),
      partage('#epreuve-' + id),
    ]),
  };
}

export function rendre(ctx, genre, id, dernierOnglet) {
  const fabrique = { competition: ficheCompetition, equipe: ficheEquipe, athlete: ficheAthlete, epreuve: ficheEpreuve }[genre];
  const vue = fabrique(ctx, id);
  const retourLabel = NOM_ONGLET[dernierOnglet] || 'Retour';
  if (!vue) {
    return { titre: 'Introuvable', retourLabel, tete: tete(null, 'Fiche introuvable', null),
      contenu: vide(ETAT.parSport.size ? 'Cette fiche n’existe pas ou plus (les résultats sont gardés 6 mois).' : 'Chargement…',
        h('a', { href: '#accueil', class: 'bouton-plein', texte: 'Retour à l’accueil' })) };
  }
  return { ...vue, titre: vue.titreDoc, retourLabel };
}

export { icone };
