// Fenêtres de choix partagées par « Mes favoris », les fiches et le premier lancement :
// ville (GPS ou recherche), équipe, équipe de France, athlète, compétition.
import { nomPays } from '../pays.js';
import { h, icone } from '../outils.js';
import { ETAT, nomSport, nomLongSport, nomCourtSport, nomEdf, estEquipe, cherche, GENRE_EDF, athletesDuSport, sportsAvecAthletes, assurerAthletes, libelleDiscipline, LIBELLE_CATEGORIE_ATHLETE } from '../modele.js';
import { ouvrirFeuille, segment } from '../composants.js';
import { villeLaPlusProche } from '../geo.js';

const MAX_SAISIE = 40;

/** Champ de recherche dans une liste fermée (rien n'est envoyé à un serveur). */
function recherche(label, elements, rendreElement, { vide = 'Aucun résultat.', max = 30 } = {}) {
  const liste = h('ul', { class: 'liste-choix' });
  const champ = h('input', { type: 'search', class: 'champ', 'aria-label': label, placeholder: label, maxlength: MAX_SAISIE, autocomplete: 'off', spellcheck: 'false' });
  const maj = () => {
    const q = champ.value.slice(0, MAX_SAISIE);
    const trouves = elements.filter((e) => !q.trim() || cherche(q, e.texte)).slice(0, max);
    liste.replaceChildren(...(trouves.length ? trouves.map((e) => h('li', {}, rendreElement(e))) : [h('li', { class: 'aide', texte: vide })]));
  };
  champ.addEventListener('input', maj);
  maj();
  return h('div', { class: 'recherche' }, [h('div', { class: 'champ-ligne' }, [icone('loupe', 18), champ]), liste]);
}

function ligneChoix(texte, detail, action, iconeNom = 'plus') {
  return h('button', { type: 'button', class: 'choix', onclick: action }, [
    h('span', { class: 'choix-txt' }, [h('span', { class: 'choix-nom', texte }), detail ? h('span', { class: 'choix-detail', texte: detail }) : null]),
    icone(iconeNom, 18),
  ]);
}

export function choisirVille(ctx, { titre = 'Ajouter une ville', choisir } = {}) {
  let fermer;
  const ajouter = (nom) => {
    if (choisir) choisir(nom); else if (!ctx.prefs.villes.includes(nom)) ctx.majPrefs({ villes: ctx.prefs.villes.concat(nom).slice(0, 6) });
    fermer();
  };
  const etat = h('p', { class: 'aide', 'aria-live': 'polite' });
  const gps = h('button', { type: 'button', class: 'bouton-plein large', onclick: async () => {
    etat.textContent = 'Recherche de votre position…';
    try {
      const nom = await villeLaPlusProche(ETAT.index.villes);
      if (nom) ajouter(nom); else etat.textContent = 'Aucune ville trouvée.';
    } catch {
      etat.textContent = 'Position non disponible ou refusée. Choisissez une ville dans la liste.';
    }
  } }, [icone('cible', 20), h('span', { texte: 'Me localiser' })]);
  const villes = ETAT.index.villes.filter((v) => !ctx.prefs.villes.includes(v.nom)).map((v) => ({ texte: v.nom }));
  fermer = ouvrirFeuille(titre, h('div', {}, [
    gps, etat,
    h('p', { class: 'aide', texte: 'Votre position reste sur le téléphone : seul le nom de la ville est gardé.' }),
    recherche('Chercher une ville', villes, (v) => ligneChoix(v.texte, null, () => ajouter(v.texte)), { vide: 'Ville pas encore disponible.' }),
  ]));
}

export function choisirEquipe(ctx) {
  let fermer;
  const villes = new Set(ctx.prefs.villes);
  const equipes = ETAT.index.equipes.filter((e) => !ctx.prefs.suivis.includes(e.id))
    .sort((a, b) => (villes.has(b.ville) - villes.has(a.ville)) || a.nom.localeCompare(b.nom, 'fr'))
    .map((e) => ({ ...e, texte: `${e.nom} ${e.ville || ''} ${nomSport(e.sport)}` }));
  fermer = ouvrirFeuille('Ajouter une équipe', recherche('Nom ou ville de l’équipe', equipes, (e) => ligneChoix(e.nom,
    [nomSport(e.sport), e.genre === 'femmes' ? 'Femmes' : null, e.ville].filter(Boolean).join(' · '), () => { ctx.basculerSuivi(e.id); fermer(); })));
}

const MAX_ATHLETES = 50;
const RECHERCHE_ATHLETE = { sport: null, nation: 'tous', categorie: 'tous' };

/** « Ajouter un athlète » : on choisit le sport, puis on cherche (2 lettres au moins) dans la liste officielle. */
export function choisirAthlete(ctx) {
  let fermer;
  const f = RECHERCHE_ATHLETE;
  const sports = sportsAvecAthletes();
  if (!sports.some((s) => s.id === f.sport)) f.sport = (sports.find((s) => ctx.prefs.sports.includes(s.id)) || sports[0] || {}).id || null;
  const zone = h('div');
  const champ = h('input', { type: 'search', class: 'champ', 'aria-label': 'Nom de l’athlète', placeholder: 'Nom de l’athlète (2 lettres au moins)', maxlength: MAX_SAISIE, autocomplete: 'off', spellcheck: 'false' });
  const liste = h('ul', { class: 'liste-choix', 'aria-live': 'polite' });
  const etat = h('p', { class: 'aide' });
  const majListe = () => {
    const q = champ.value.slice(0, MAX_SAISIE).trim();
    const tous = f.sport ? athletesDuSport(f.sport).filter((a) => !ctx.prefs.suivis.includes(a.id)
      && (f.nation === 'tous' || a.nation === 'FRA') && (f.categorie === 'tous' || a.categorie === 'junior')) : [];
    const trouves = (q.length >= 2 ? tous.filter((a) => cherche(q, a.nom)) : tous).slice(0, MAX_ATHLETES);
    etat.textContent = !f.sport ? 'Aucune liste d’athlètes pour l’instant.'
      : q.length >= 2 ? `${trouves.length === MAX_ATHLETES ? 'Plus de ' + MAX_ATHLETES : trouves.length} résultat${trouves.length > 1 ? 's' : ''}.`
        : `${tous.length} athlète${tous.length > 1 ? 's' : ''} : tapez 2 lettres du nom pour chercher.`;
    liste.replaceChildren(...trouves.map((a) => h('li', {}, ligneChoix(a.nom,
      [nomPays(a.nation), LIBELLE_CATEGORIE_ATHLETE[a.categorie], (a.disciplines || []).map(libelleDiscipline).filter(Boolean).slice(0, 2).join(', ')].filter(Boolean).join(' · '),
      () => { ctx.basculerSuivi(a.id); fermer(); }))));
  };
  const majFiltres = () => {
    const puces = h('div', { class: 'puces', role: 'group', 'aria-label': 'Sport' }, sports.map((s) => h('button', {
      type: 'button', class: 'puce' + (f.sport === s.id ? ' actif' : ''), 'aria-pressed': f.sport === s.id ? 'true' : 'false', 'aria-label': nomLongSport(s.id),
      onclick: () => { f.sport = s.id; charger(); },
    }, [icone(s.id, 18), h('span', { texte: nomCourtSport(s.id) })])));
    zone.replaceChildren(puces, h('div', { class: 'filtres-ligne' }, [
      segment('Nation', [{ id: 'tous', label: 'Tous' }, { id: 'fra', label: 'Français', icone: 'france', aria: 'Français seulement' }], f.nation, (v) => { f.nation = v; majFiltres(); }),
      segment('Catégorie', [{ id: 'tous', label: 'Toutes' }, { id: 'junior', label: 'Juniors', aria: 'Juniors seulement' }], f.categorie, (v) => { f.categorie = v; majFiltres(); }),
    ]));
    majListe();
  };
  const charger = async () => {
    majFiltres();
    if (f.sport && await assurerAthletes(f.sport)) majFiltres();
  };
  champ.addEventListener('input', majListe);
  fermer = ouvrirFeuille('Ajouter un athlète', h('div', {}, [
    zone,
    h('div', { class: 'recherche' }, [h('div', { class: 'champ-ligne' }, [icone('loupe', 18), champ]), etat, liste]),
    h('p', { class: 'aide', texte: 'Listes officielles (FIS, IBU, UCI, World Aquatics) : tous les Français classés et les meilleurs étrangers.' }),
  ]));
  charger();
}

export function choisirCompetition(ctx) {
  let fermer;
  const comps = ETAT.index.competitions.filter((c) => !ctx.prefs.suivis.includes('comp:' + c.id) && ETAT.index.sports.some((s) => s.id === c.sport))
    .map((c) => ({ ...c, texte: `${c.nom} ${nomSport(c.sport)}` }));
  fermer = ouvrirFeuille('Ajouter une compétition', recherche('Nom de la compétition', comps, (c) => ligneChoix(c.nom,
    [nomSport(c.sport), c.genre === 'femmes' ? 'Femmes' : null].filter(Boolean).join(' · '), () => { ctx.basculerSuivi('comp:' + c.id); fermer(); })));
}

/** Liste des équipes de France : un sport par ligne, boutons Hommes / Femmes (ou « Pilotes »). */
export function lignesEquipesDeFrance(ctx, rafraichir) {
  const parSport = new Map();
  for (const e of ETAT.index.equipesDeFrance) {
    if (!ETAT.index.sports.some((s) => s.id === e.sport)) continue;
    if (!parSport.has(e.sport)) parSport.set(e.sport, []);
    parSport.get(e.sport).push(e);
  }
  return h('ul', { class: 'liste-edf' }, [...parSport.entries()].map(([sport, lst]) => h('li', { class: 'edf' }, [
    icone(sport, 22),
    h('span', { class: 'edf-nom', texte: nomLongSport(sport) }),
    h('span', { class: 'edf-boutons' }, lst.map((e) => {
      const on = ctx.prefs.suivis.includes(e.id);
      return h('button', { type: 'button', class: 'bascule' + (on ? ' actif' : ''), 'aria-pressed': on ? 'true' : 'false', 'aria-label': nomEdf(e.id),
        onclick: () => { ctx.basculerSuivi(e.id); rafraichir(); }, texte: e.genre === 'm' ? 'Pilotes' : GENRE_EDF[e.genre] });
    })),
  ])));
}

export function choisirEquipeDeFrance(ctx) {
  const zone = h('div');
  const maj = () => zone.replaceChildren(lignesEquipesDeFrance(ctx, maj));
  maj();
  ouvrirFeuille('Les équipes de France', h('div', {}, [
    h('p', { class: 'aide', texte: 'Pour les sports individuels, cela couvre tous les Français et Françaises engagés.' }), zone]));
}

export { estEquipe };
