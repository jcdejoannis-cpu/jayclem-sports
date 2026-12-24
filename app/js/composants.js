// Morceaux d'interface réutilisés par tous les écrans (style A2 « Panneau de score »).
import { nomPays } from './pays.js';
import { h, icone, lienExterne, date, heure, sansHeure, plageDates, jourEtMois, cleJour } from './outils.js';
import { ETAT, nomSport, nomLongSport, idEquipe, libelleDiscipline, motEtapes, rang, formeTexte, nomSuivi, jourAffiche, ficheDuSuivi, estAVenir, nomEvenement } from './modele.js';
import { idValide } from './preferences.js';

export const lienFiche = (genre, id) => `#${genre}-${encodeURIComponent(id)}`;

/** Adresse de la fiche d'un favori (équipe, athlète ou compétition). */
export function lienFavori(id) { const f = ficheDuSuivi(id); return lienFiche(f.genre, f.id); }

// ---- Cœur : ajoute aux favoris, ou retire ----
export const ACTIONS = { basculerSuivi: () => {}, basculerProgramme: () => {}, annoncer: () => {} };  // rempli par app.js au démarrage
export function coeur(id, nom) {
  if (!idValide(id)) return null;
  const on = ETAT.prefs.suivis.includes(id);
  return h('button', { type: 'button', class: 'coeur' + (on ? ' actif' : ''), 'aria-pressed': on ? 'true' : 'false', 'aria-label': `Favori : ${nom}`,
    'data-coeur': id, onclick: () => ACTIONS.basculerSuivi(id) }, icone('coeur', 20));
}

// ---- Chaînes TV : nom, pastille Gratuit / Payant écrite en texte, lien « Regarder » ----
const partiel = (c, type) => (c.partiel === true ? h('span', { class: 'acces', texte: type === 'match' ? 'certains matchs' : 'certaines courses' }) : null);

export function chaines(tv, type) {
  if (!tv || !tv.length) return h('p', { class: 'tv-vide', texte: 'Pas de diffusion TV connue' });
  const liste = h('ul', { class: 'tv', 'aria-label': 'Où regarder' }, tv.map((c) => h('li', { class: 'tv-ligne' }, [
    h('span', { class: 'tv-nom', texte: c.chaine }),
    h('span', { class: 'pastille ' + (c.acces === 'gratuit' ? 'gratuit' : c.acces === 'payant' ? 'payant' : 'inconnu'),
      texte: c.acces === 'gratuit' ? 'Gratuit' : c.acces === 'payant' ? 'Payant' : 'Accès ?' }),
    partiel(c, type),
    lienExterne(c.url, 'Regarder', 'regarder', `Regarder sur ${c.chaine} (nouvel onglet)`) || h('span', { class: 'regarder-vide' }),
  ])));
  // Une seule mention par match (et non une pastille par chaîne) tant que les chaînes ne sont pas confirmées.
  return tv.every((c) => c.confirme === true) ? liste : h('div', {}, [liste, h('p', { class: 'tv-note', texte: 'Programme TV à vérifier auprès de la chaîne' })]);
}

/** Chaînes d'une ligne de liste, sur une seule ligne, les gratuites d'abord (la mention « à vérifier » est en bas de page). */
export function chainesCourtes(tv, type) {
  if (!tv || !tv.length) return null;
  const ordre = { gratuit: 0, payant: 1 };
  const tri = [...tv].sort((a, b) => (ordre[a.acces] ?? 2) - (ordre[b.acces] ?? 2));
  return h('ul', { class: 'tv-courte' + (tv.every((c) => c.confirme === true) ? '' : ' a-verifier'), 'aria-label': 'Où regarder' }, tri.map((c) => h('li', {}, [
    lienExterne(c.url, c.chaine, 'tv-lien', `Regarder sur ${c.chaine} (nouvel onglet)`) || h('span', { class: 'tv-nom', texte: c.chaine }),
    h('span', { class: 'acces acces-' + (c.acces === 'gratuit' || c.acces === 'payant' ? c.acces : 'inconnu'),
      texte: c.acces === 'gratuit' ? 'Gratuit' : c.acces === 'payant' ? 'Payant' : 'Accès ?' }),
    partiel(c, type),
  ])));
}

// ---- « Ajouter à mon programme » : met le match ou la course dans « Mon programme » (vues/programme.js), ou l'en retire ----
export function boutonVoir(e, { grand = false } = {}) {
  const on = ETAT.prefs.programme.some((x) => x.id === e.id);
  if (!estAVenir(e) || (e.statut === 'reporte' && !on)) return null;
  const texte = on ? 'Dans mon programme' : 'Ajouter à mon programme';
  return h('button', { type: 'button', class: (grand ? 'bouton-cadre bouton-voir-large' : 'bouton-voir') + (on ? ' actif' : ''),
    'aria-label': `${texte} : ${nomEvenement(e)}${on ? '. Toucher pour le retirer' : ''}`, 'data-voir': e.id, onclick: () => ACTIONS.basculerProgramme(e) }, [icone(on ? 'coche' : 'plus', grand ? 20 : 16), h('span', { texte })]);
}

// ---- « Mon calendrier » (dans « Mon programme ») : le fichier de calendrier préparé par le robot (collector/agenda.py) ----
export function lienAgenda(e) {
  if (!ETAT.index.agenda || e.statut !== 'a_venir' || !/^[a-z0-9_.:-]{1,80}$/.test(e.id)) return null;
  const nom = nomEvenement(e);
  const chemin = `data/agenda/${e.id.replace(/[^a-z0-9_-]/g, '_')}.ics`;
  const iphone = 'standalone' in navigator;   // iPhone et iPad seulement
  const installee = navigator.standalone === true;
  return h('a', { href: chemin, target: iphone ? null : '_blank', rel: 'noopener', type: 'text/calendar',
    onclick: installee ? (ev) => { ev.preventDefault(); agendaIphone(chemin, nom); } : null, class: 'bouton-ligne lien-agenda', 'aria-label': `Mettre dans mon calendrier : ${nom}` },
  [icone('agenda', 16), h('span', { texte: 'Mon calendrier' })]);
}

/** iPhone, appli installée : sa fenêtre interne ne sait pas lire un calendrier (page blanche, constaté le 23/12/2026).
 *  On ouvre donc le fichier dans Safari ; sinon on le confie à la fenêtre de partage du téléphone. */
function agendaIphone(chemin, nom) {
  const url = new URL(chemin, location.href).href;
  const envoyer = h('button', { type: 'button', class: 'bouton-cadre large', hidden: true, texte: 'Autre façon : partager le fichier' });
  ouvrirFeuille('Mettre dans mon calendrier', h('div', { class: 'feuille-agenda' }, [
    h('p', { class: 'choix-nom', texte: nom }),
    h('a', { href: url.replace(/^https?:/, 'x-safari-https:'), class: 'bouton-plein large' }, [icone('agenda', 20), h('span', { texte: 'Ouvrir le calendrier' })]),
    h('p', { class: 'aide', texte: 'Safari s’ouvre et propose d’ajouter l’événement. Revenez ensuite dans JayClem.' }),
    envoyer,
  ]));
  // Le fichier est lu d'avance : l'iPhone n'autorise le partage que dans l'instant qui suit le toucher.
  fetch(chemin, { credentials: 'omit' }).then((r) => (r.ok ? r.blob() : null)).then((b) => {
    const fichier = b && new File([b], 'evenement.ics', { type: 'text/calendar' });
    if (!fichier || !navigator.canShare || !navigator.canShare({ files: [fichier] })) return;
    envoyer.hidden = false;
    envoyer.addEventListener('click', () => navigator.share({ files: [fichier] }).catch((e) => { if (e.name !== 'AbortError') ACTIONS.annoncer('Partage impossible sur cet appareil.'); }));
  }).catch(() => {});
}

// ---- « Suivre dans mon calendrier » : le calendrier d'une équipe, que le téléphone relit tout seul (abonnement) ----
export function boutonCalendrierEquipe(id, nom) {
  if (!ETAT.index.agendaEquipes || !idValide(id)) return null;
  return h('div', { class: 'ajouts' }, h('button', { type: 'button', class: 'bouton-cadre', onclick: () => suivreCalendrier(id, nom) },
    [icone('agenda', 20), h('span', { texte: 'Suivre dans mon calendrier' })]));
}

function suivreCalendrier(id, nom) {
  // Même règle de nom que le robot (collector/agenda.py, nom_fichier) : l'adresse mène toujours à ce site.
  const url = new URL(`data/agenda/equipes/${id.replace(/[^a-z0-9_-]/g, '_')}.ics`, location.href).href;
  const apple = /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent);
  const android = /Android/.test(navigator.userAgent);
  const copier = (texte) => h('button', { type: 'button', class: 'bouton-cadre large', texte, onclick: async () => {
    try { await navigator.clipboard.writeText(url); ACTIONS.annoncer('Adresse du calendrier copiée.'); } catch { ACTIONS.annoncer('Copie impossible sur cet appareil.'); }
  } });
  const aide = (texte) => h('p', { class: 'aide', texte });
  let corps;
  if (apple) {
    corps = [h('a', { href: url.replace(/^https?:/, 'webcal:'), class: 'bouton-plein large' }, [icone('agenda', 20), h('span', { texte: 'S’abonner' })]),
      aide('Votre calendrier s’ouvre et vous demande de confirmer.'),
      copier('Autre calendrier : copier l’adresse')];
  } else if (android) {
    corps = [aide('Google Agenda accepte cet abonnement seulement depuis un ordinateur. À faire une seule fois : ouvrez cette fiche sur un ordinateur, puis touchez ce même bouton. Les matchs arriveront ensuite sur votre téléphone.'),
      copier('Copier l’adresse du calendrier')];
  } else {
    corps = [copier('1. Copier l’adresse du calendrier'),
      lienExterne('https://calendar.google.com/calendar/r/settings/addbyurl', '2. Ouvrir Google Agenda', 'bouton-cadre large', '2. Ouvrir Google Agenda (nouvel onglet)'),
      aide('3. Dans Google Agenda, collez l’adresse dans « URL de l’agenda », puis validez. Outlook accepte aussi cette adresse.')];
  }
  ouvrirFeuille('Suivre dans mon calendrier', h('div', { class: 'feuille-agenda' }, [
    h('p', { class: 'choix-nom', texte: nom }),
    aide('Tous les matchs de l’équipe, avec les changements d’horaire et les scores. La mise à jour peut prendre quelques heures, parfois une journée.'),
    ...corps,
  ]));
}

function lienCompetition(e) {
  return h('a', { href: lienFiche('competition', e.competition_id), class: 'lien-comp', texte: e.competition });
}

const idDansMatch = (e, nom) => (e.edf && nom === 'France' ? e.edf : idEquipe(e.sport, nom, e.genre));
function nomEquipe(e, nom) {
  const f = e.genre === 'femmes' ? h('abbr', { class: 'mention-f', title: 'Équipe féminine', texte: ' F' }) : null;
  return h('a', { href: lienFiche('equipe', idDansMatch(e, nom)), class: 'equipe' }, [nom, f]);
}

/** Une de mes équipes joue-t-elle chez elle ? (rien si aucune, ou si les deux sont dans mes favoris) */
function coteFavori(e) {
  const [dom, ext] = [e.domicile, e.exterieur].map((nom) => ETAT.prefs.suivis.includes(idDansMatch(e, nom)));
  return dom === ext ? null : dom ? 'Domicile' : 'Extérieur';
}

/** Le nom du sport, sous les équipes ou la course. */
export const nomDuSport = (id) => h('p', { class: 'nom-sport', texte: nomLongSport(id) });

/** Le jour, puis le mois en dessous (« lun. 28 » / « déc. »). */
export const jourDeCase = (d) => jourEtMois(d, ETAT.maintenant).map((t, i) => (t ? h('span', { class: i ? 'case-mois' : 'case-jour', texte: t }) : null));

/** Case de gauche d'un événement à venir : le jour et le mois (ou « ce soir », « 12–14 mars »), puis l'heure si elle est publiée. */
export function caseEvenement(e, sport) {
  const d = date(e.debut);
  const auj = cleJour(jourAffiche(e)) === cleJour(ETAT.maintenant);
  const plusieursJours = e.type === 'epreuve' && e.fin && cleJour(date(e.fin)) !== cleJour(d);
  const h1 = plusieursJours || sansHeure(e.debut) ? null : heure(d);
  const jour = plusieursJours ? plageDates(e.debut, e.fin, ETAT.maintenant) : auj && h1 && h1 >= '18' ? 'ce soir' : null;
  return h('div', { class: 'case case-petite' + (auj ? ' case-auj' : '') }, [
    jour ? h('span', { class: 'case-jour', texte: jour }) : jourDeCase(d),
    h1 ? h('span', { class: 'case-txt', texte: h1 }) : null,
    sport ? h('span', { class: 'case-sport', title: nomSport(e.sport) }, icone(e.sport, 24)) : null,
  ]);
}

/** Une ligne d'agenda : un match ou une épreuve. `pour` : le favori concerné ; `sport` : montrer le dessin et le nom du sport (inutile dans une fiche) ;
 *  `actions` : les boutons de « Mon programme », à la place de « Ajouter à mon programme ». */
export function ligneEvenement(e, { pour, sport = true, actions } = {}) {
  const enCours = e.statut === 'en_cours';
  const corps = [];
  if (pour) corps.push(h('p', { class: 'pour', texte: pour }));
  if (enCours) corps.push(h('p', { class: 'direct', texte: 'En cours' }));
  if (e.statut === 'reporte' || e.statut === 'annule') corps.push(h('p', { class: 'direct', texte: e.statut === 'reporte' ? 'Reporté' : 'Annulé' }));
  if (e.type === 'match') {
    corps.push(h('div', { class: 'equipes' }, [e.domicile, e.exterieur].map((nom) => h('p', { class: 'nom-coeur' }, [nomEquipe(e, nom), coeur(idDansMatch(e, nom), nom)]))));
    if (sport) corps.push(nomDuSport(e.sport));
    corps.push(h('p', { class: 'meta' }, [lienCompetition(e), coteFavori(e) ? ` · ${coteFavori(e)}` : e.ville_domicile ? ` · à ${e.ville_domicile}` : '']));
  } else {
    corps.push(h('div', { class: 'equipes' }, [
      h('p', { class: 'nom-coeur' }, [h('a', { href: lienFiche('epreuve', e.id), class: 'equipe', texte: e.nom }), coeur('comp:' + e.competition_id, e.competition)]),
      h('p', { class: 'lieu-epreuve', texte: [e.ville, nomPays(e.pays)].filter(Boolean).join(', ') })]));
    if (sport) corps.push(nomDuSport(e.sport));
    const discipline = libelleDiscipline(e.discipline);
    const details = [[nomSport(e.sport), nomLongSport(e.sport)].includes(discipline) ? '' : discipline, e.en_france ? 'En France' : e.pays ? 'À l’étranger' : ''].filter(Boolean).join(' · ');
    corps.push(h('p', { class: 'meta' }, [lienCompetition(e), details ? ' · ' + details : '']));
    if (!e.date_confirmee) corps.push(h('p', { class: 'a-confirmer', texte: 'Date à confirmer' }));
    if (e.etapes && e.etapes.length > 1) corps.push(h('p', { class: 'meta', texte: `${e.etapes.length} ${motEtapes(e.sport)}` }));
  }
  corps.push(chainesCourtes(e.tv, e.type), actions || boutonVoir(e));
  return h('li', { class: 'ligne' + (enCours ? ' ligne-direct' : '') }, [caseEvenement(e, sport), h('div', { class: 'ligne-corps' }, corps)]);
}

/** Une liste continue : chaque ligne porte sa date (plus de bandeau par jour depuis l'étape 24). */
export const listeLignes = (evenements, ligne = (e) => ligneEvenement(e)) => h('ul', { class: 'lignes' }, evenements.map(ligne));

// ---- Forme : tuiles V / N / D ou places ----
export function tuilesForme(forme) {
  return h('span', { class: 'tuiles', role: 'img', 'aria-label': formeTexte(forme) },
    forme.map((x) => h('span', { class: 'tuile tuile-' + x, 'aria-hidden': 'true', texte: x })));
}
export function tuilesPlaces(rangs) {
  return h('span', { class: 'tuiles', role: 'img', 'aria-label': 'Places, de la plus ancienne à la plus récente : ' + rangs.map(rang).join(', ') },
    rangs.map((r) => h('span', { class: 'tuile ' + (r <= 3 ? 'tuile-V' : 'tuile-N'), 'aria-hidden': 'true', texte: rang(r) })));
}

/** Case de gauche d'un résultat : la date et le sport. */
const caseResultat = (e, sport) => h('div', { class: 'case case-petite' }, [
  jourDeCase(date(e.debut)),
  sport ? h('span', { class: 'case-sport', title: nomSport(e.sport) }, icone(e.sport, 24)) : null,
]);

/** Résultat d'un match : équipes et score en cases. */
export function ligneScore(e, { pour, sport = true, actions } = {}) {
  const gagne = (a, b) => (a > b ? ' gagnant' : '');
  return h('li', { class: 'ligne' }, [
    caseResultat(e, sport),
    h('div', { class: 'ligne-corps' }, [
      pour ? h('p', { class: 'pour', texte: pour }) : null,
      h('div', { class: 'score' }, [
        nomEquipe(e, e.domicile), h('span', { class: 'score-case' + gagne(e.score_domicile, e.score_exterieur), texte: e.score_domicile }), coeur(idDansMatch(e, e.domicile), e.domicile),
        nomEquipe(e, e.exterieur), h('span', { class: 'score-case' + gagne(e.score_exterieur, e.score_domicile), texte: e.score_exterieur }), coeur(idDansMatch(e, e.exterieur), e.exterieur),
      ]),
      sport ? nomDuSport(e.sport) : null,
      h('p', { class: 'meta' }, lienCompetition(e)),
      actions || null,
    ]),
  ]);
}

/** Résultat d'une épreuve : podium en 3 cases puis « Français : … ». */
export function ligneEpreuveResultat(e, { pour, sport = true, actions } = {}) {
  const r = e.resultat || { podium: [], francais: [] };
  return h('li', { class: 'ligne' }, [
    caseResultat(e, sport),
    h('div', { class: 'ligne-corps' }, [
      pour ? h('p', { class: 'pour', texte: pour }) : null,
      h('div', { class: 'equipes' }, h('p', { class: 'nom-coeur' }, [h('a', { href: lienFiche('epreuve', e.id), class: 'equipe', texte: e.nom }), coeur('comp:' + e.competition_id, e.competition)])),
      sport ? nomDuSport(e.sport) : null,
      h('p', { class: 'meta' }, [lienCompetition(e), ' · ', [e.ville, nomPays(e.pays)].filter(Boolean).join(', ')]),
      podium(r),
      actions || null,
    ]),
  ]);
}

export function podium(r) {
  if (!r || !r.podium || !r.podium.length) return h('p', { class: 'meta', texte: 'Résultat pas encore publié' });
  const fr = (r.francais || []).filter((p) => p.rang > 3 || !r.podium.some((q) => q.nom === p.nom));
  return h('div', { class: 'podium-bloc' }, [
    h('ol', { class: 'podium' }, r.podium.map((p) => h('li', { class: 'marche' + (p.nation === 'FRA' ? ' marche-fr' : '') }, [
      h('span', { class: 'marche-rang', texte: rang(p.rang) }),
      h('span', { class: 'marche-nom', texte: p.nom }),
      h('span', { class: 'marche-detail', texte: [p.nation, p.ecart].filter(Boolean).join(' · ') }),
    ]))),
    fr.length ? h('p', { class: 'francais' }, [h('strong', { texte: 'Français : ' }), fr.map((p) => `${rang(p.rang)} ${p.nom}`).join(', ')]) : null,
    r.leader ? h('p', { class: 'meta', texte: `Leader : ${r.leader.nom}` }) : null,
  ]);
}

// ---- Choix (boutons à bascule) ----
export function segment(aria, options, valeur, choisir, classe = '') {
  return h('div', { class: 'segment ' + classe, role: 'group', 'aria-label': aria }, options.map((o) =>
    h('button', { type: 'button', class: 'seg' + (o.id === valeur ? ' actif' : ''), 'aria-pressed': o.id === valeur ? 'true' : 'false',
      'aria-label': o.aria || null, onclick: () => choisir(o.id) }, [o.icone ? icone(o.icone, 18) : null, h('span', { texte: o.label })])));
}

// ---- Feuille (fenêtre qui monte du bas) ----
let retourFocus = null;
export function ouvrirFeuille(titre, contenu, { onFermer } = {}) {
  const fond = document.getElementById('feuille');
  retourFocus = document.activeElement;
  const fermer = () => { fond.hidden = true; fond.replaceChildren(); document.removeEventListener('keydown', echap); if (onFermer) onFermer(); if (retourFocus) retourFocus.focus(); };
  const echap = (ev) => { if (ev.key === 'Escape') fermer(); };
  const titreId = 'feuille-titre';
  const boite = h('div', { class: 'feuille', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': titreId }, [
    h('div', { class: 'feuille-tete' }, [
      h('h2', { id: titreId, class: 'titre-2', texte: titre }),
      h('button', { type: 'button', class: 'bouton-icone', 'aria-label': 'Fermer', onclick: fermer }, icone('croix', 20)),
    ]),
    contenu,
  ]);
  fond.replaceChildren(boite);
  fond.hidden = false;
  fond.onclick = (ev) => { if (ev.target === fond) fermer(); };
  document.addEventListener('keydown', echap);
  boite.querySelector('button').focus();
  return fermer;
}

/** Bouton cœur avec son texte, en haut d'une fiche. */
export function boutonFavori(id) {
  const on = ETAT.prefs.suivis.includes(id);
  return h('button', { type: 'button', class: 'bouton-favori' + (on ? ' actif' : ''), 'aria-pressed': on ? 'true' : 'false', 'aria-label': `Favori : ${nomSuivi(id)}`,
    'data-coeur': id, onclick: () => ACTIONS.basculerSuivi(id) }, [icone('coeur', 18), h('span', { texte: on ? 'Favori' : 'Mettre en favori' })]);
}

export const titre2 = (texte, extra) => h('div', { class: 'titre-ligne' }, [h('h2', { class: 'titre-2', texte }), extra || null]);
export const vide = (texte, action) => h('div', { class: 'vide' }, [h('p', { texte }), action || null]);
