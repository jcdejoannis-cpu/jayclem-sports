// Mes favoris : une carte par favori (forme, prochain rendez-vous, dernier résultat), sous une recherche unique ;
// puis le thème et les données. Au tout premier lancement, l'appli s'ouvre ici.
import { h, icone, lienExterne, date, cleJour, heure, sansHeure, jourCourt } from '../outils.js';
import { ETAT, nomSport, tousLesEvenements, estAVenir, estResultat, estEquipe, estEdf, partiesEdf, concerne, suiviConnu, sportDuSuivi, nomSuivi,
  jourAffiche, analyseEquipe, analyseAthlete, equipeParId, personnes, idAthlete, rang, noteAncienne, sportsAvecAthletes, assurerAthletes } from '../modele.js';
import { titre2, segment, coeur, lienFavori, nomDuSport, tuilesForme, tuilesPlaces } from '../composants.js';
import { blocInstaller, blocPartager, blocAPropos, installerDabord, surveillerInstallation } from './partage.js';
import { MAX_SAISIE, MAX_RESULTATS, idees, chercher } from './recherche.js';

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
      h('span', { class: 'resume-nom' }, [sportId ? icone(sportId, 22) : null, h('span', { texte: nomSuivi(id) }),
        eq && eq.genre === 'femmes' ? h('abbr', { class: 'mention-f', title: 'Équipe féminine', texte: 'F' }) : null]),
      formeDe(id),
    ]),
    sportId ? nomDuSport(sportId) : null,
    prochain ? ligne(prochain, texteProchain(prochain), 'Prochain : ', ' resume-prochain') : h('p', { class: 'resume-ligne aide', texte: 'Pas de date à venir publiée.' }),
    dernier ? ligne(dernier, texteResultat(id, dernier), 'Dernier : ') : null,
    ancienne ? h('p', { class: 'resume-ancien', texte: ancienne }) : null,
    h('span', { class: 'resume-fleche', 'aria-hidden': 'true' }, icone('suite', 18)),
  ]), coeur(id, nomSuivi(id))]);
}

/** Mes favoris en cartes : ceux qui jouent bientôt d'abord, ceux sans date à venir ensuite, puis ceux sans aucune donnée. */
function blocFavoris(ctx) {
  const { suivis } = ctx.prefs;
  if (!suivis.length) return null;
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

// ---------------------------------------------------------------- l'écran : recherche, cartes, idées, réglages
let VUE = null;   // l'écran affiché : gardé d'un dessin à l'autre, pour ne jamais couper une saisie en cours

export function rendre(ctx) {
  if (!VUE || !VUE.contenu.isConnected) VUE = creer(ctx);
  VUE.maj();
  return { titre: 'Mes favoris', contenu: VUE.contenu };
}

function creer(ctx) {
  const debut = !ctx.prefs.suivis.length;      // l'explication et les idées restent en place tant qu'on est sur cet écran
  const aProposer = debut ? idees() : [];     // seulement pour bien commencer : retirées dès qu'on a un favori (demande du propriétaire, 24/12/2026)
  let ancre = null;                            // la ligne qu'on vient de toucher : elle reste sous le doigt quand une carte s'ajoute au-dessus
  const ligne = (x) => {
    const texte = h('span', { class: 'choix-txt' }, [h('span', { class: 'choix-nom', texte: x.nom }), h('span', { class: 'choix-detail', texte: x.detail })]);
    if (x.actus) return h('li', { class: 'ligne-favori' }, [icone(x.sport, 22), texte, lienExterne(x.actus.url, 'Actus', 'lien-ext', x.actus.titre)]);
    const on = ctx.prefs.suivis.includes(x.id);
    return h('li', {}, h('button', { type: 'button', class: 'ligne-favori' + (on ? ' actif' : ''), role: 'checkbox', 'aria-checked': on ? 'true' : 'false', 'data-favori': x.id,
      onclick: () => { ancre = x.id; ctx.basculerSuivi(x.id); } }, [icone(sportDuSuivi(x.id), 22), texte, icone('coeur', 22)]));
  };
  const lignes = (l) => h('ul', { class: 'lignes-favoris' }, l.map(ligne));

  const champ = h('input', { type: 'search', class: 'champ', 'aria-label': 'Chercher une équipe, un athlète ou une compétition', placeholder: 'Équipe, athlète, compétition…', maxlength: MAX_SAISIE, autocomplete: 'off', spellcheck: 'false' });
  const effacer = h('button', { type: 'button', class: 'bouton-icone petit', 'aria-label': 'Effacer la recherche', hidden: true, onclick: () => { champ.value = ''; maj(); champ.focus(); } }, icone('croix', 18));
  const etat = h('p', { class: 'aide', 'aria-live': 'polite' });
  const trouves = h('div', {});
  const cartes = h('section', { class: 'bloc', 'aria-label': 'Mes favoris' });
  const propositions = h('div', {});
  const theme = h('div', {});
  const installer = h('div', {});
  const enTete = debut && installerDabord();   // iPhone, premier lancement dans Safari : installer passe avant les favoris
  const page = h('div', {}, [cartes,
    aProposer.length ? h('section', { class: 'bloc' }, [titre2('Idées à ajouter'), propositions]) : null,
    enTete ? null : installer, blocPartager(),
    h('section', { class: 'bloc' }, [titre2('Affichage'), theme]),
    h('section', { class: 'bloc' }, [titre2('Mes données'),
      h('p', { class: 'aide', texte: 'Vos choix restent sur ce téléphone. Aucun compte, aucun envoi.' }),
      h('div', { class: 'ajouts' }, h('button', { type: 'button', class: 'puce-ajout', onclick: effacerMesChoix, texte: 'Effacer mes choix' }))]), blocAPropos()]);
  const contenu = h('div', { class: 'suivis' }, [
    enTete ? installer : null,
    debut ? h('div', { class: 'debut' }, [h('h2', { class: 'titre-2', texte: 'Quelles équipes aimez-vous ?' }),
      h('p', { class: 'aide', texte: 'Touchez leur cœur : leurs matchs et leurs résultats s’afficheront en premier. Vos choix restent sur ce téléphone.' })]) : null,
    h('div', { class: 'champ-ligne' }, [icone('loupe', 18), champ, effacer]), etat, trouves, page]);

  const place = () => { const x = ancre && contenu.isConnected ? [...contenu.querySelectorAll('.ligne-favori')].find((l) => l.dataset.favori === ancre) : null; return x ? x.getBoundingClientRect().top : null; };
  function maj() {
    const avant = place();
    const q = champ.value.slice(0, MAX_SAISIE).trim();
    const enRecherche = q.length >= 2;
    effacer.hidden = !champ.value;
    page.hidden = enRecherche;
    trouves.hidden = !enRecherche;
    if (enRecherche) {
      const r = chercher(q);
      etat.textContent = r.length === MAX_RESULTATS ? `Les ${MAX_RESULTATS} premiers résultats : précisez le nom.` : `${r.length || 'Aucun'} résultat${r.length > 1 ? 's' : ''}.`;
      trouves.replaceChildren(lignes(r));
    } else {
      etat.textContent = 'Un club, une ville, un pays ou un sport : « Gap », « France », « hockey »…';
      cartes.replaceChildren(blocFavoris(ctx) || '');
      cartes.hidden = !cartes.firstElementChild;
      propositions.replaceChildren(lignes(aProposer));
      installer.replaceChildren(blocInstaller() || '');
      theme.replaceChildren(segment('Thème', [{ id: 'sombre', label: 'Sombre', icone: 'lune' }, { id: 'clair', label: 'Clair', icone: 'soleil' }],
        ctx.prefs.theme, (t) => ctx.majPrefs({ theme: t }), 'segment-large'));
    }
    const apres = place();
    if (avant !== null && apres !== null && avant !== apres) window.scrollBy(0, apres - avant);
  }
  surveillerInstallation(() => installer.replaceChildren(blocInstaller() || ''));
  let listesDemandees = false;
  champ.addEventListener('input', () => {
    ancre = null;
    maj();
    if (listesDemandees || champ.value.trim().length < 2) return;
    listesDemandees = true;   // les listes d'athlètes ne sont téléchargées que si on cherche quelqu'un
    Promise.all(sportsAvecAthletes().map((s) => assurerAthletes(s.id))).then((r) => { if (r.some(Boolean)) maj(); });
  });
  return { maj, contenu };
}

function effacerMesChoix() {
  if (!window.confirm('Effacer vos favoris et votre programme de ce téléphone ?')) return;
  try { localStorage.clear(); } catch { /* rien */ }
  location.hash = '#agenda';
  location.reload();
}
