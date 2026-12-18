// Accueil : ma page. Aujourd'hui, mes prochains rendez-vous, mes derniers résultats, près de chez moi.
import { h, icone, date, cleJour } from '../outils.js';
import { ETAT, tousLesEvenements, estAVenir, suivisDe, nomSuivi, cotesDansMesVilles, aujourdhui, distanceKm, procheDeMesVilles, texteDistance } from '../modele.js';
import { ligneEvenement, titre2, vide, ouvrirFeuille } from '../composants.js';
import { BLOCS } from '../preferences.js';
import { resumesFavoris } from './resultats.js';

const TITRES = { auj: "Aujourd'hui", rdv: 'Mes prochains rendez-vous', res: 'Mes favoris', pres: 'Ce week-end près de chez moi' };
const texteRayon = (r) => (r ? `dans un rayon de ${r} km` : 'dans mes villes');

function pourQui(e) {
  const s = suivisDe(e);
  if (s.length) return 'Vous suivez ' + nomSuivi(s[0]).replace(/^(Les |Le |La )/, (m) => m.toLowerCase());
  const { dom, ext } = cotesDansMesVilles(e);
  if (dom) return `À ${e.ville_domicile}`;
  if (ext) return `${e.ville_exterieur} à l’extérieur`;
  return matchPres(e);
}

/** Match joué dans le rayon autour de mes villes (hors mes villes) : « À Briançon · à 70 km de Gap ». */
function matchPres(e) {
  if (e.type !== 'match' || !ETAT.prefs.sports.includes(e.sport)) return null;
  const p = procheDeMesVilles(e.ville_domicile);
  return p && p.km > 0 ? `À ${e.ville_domicile} · ${texteDistance(p)}` : null;
}

function blocAujourdhui(evts) {
  const liste = evts.filter((e) => aujourdhui(e) && (suivisDe(e).length || cotesDansMesVilles(e).dom || cotesDansMesVilles(e).ext || matchPres(e)));
  if (!liste.length) return h('p', { class: 'aide marge', texte: 'Rien aujourd’hui pour vos équipes et athlètes.' });
  return h('ul', { class: 'lignes' }, liste.map((e) => ligneEvenement(e, { pour: pourQui(e) })));
}

function blocRendezVous(evts, prefs) {
  const prochains = [];
  for (const id of prefs.suivis) {
    const e = evts.find((x) => !aujourdhui(x) && suivisDe(x, [id]).length);
    if (e && !prochains.some((p) => p.e === e)) prochains.push({ e, id });
  }
  prochains.sort((a, b) => (a.e.debut < b.e.debut ? -1 : 1));
  if (!prochains.length) {
    return vide(prefs.suivis.length ? 'Pas encore de date publiée pour vos suivis.' : 'Suivez des équipes ou des athlètes pour voir leurs prochains rendez-vous ici.',
      prefs.suivis.length ? null : h('a', { href: '#suivis', class: 'bouton-plein', texte: 'Choisir mes suivis' }));
  }
  return h('ul', { class: 'lignes' }, prochains.slice(0, 8).map(({ e, id }) => ligneEvenement(e, { pour: nomSuivi(id), caseJour: true })));
}

function blocResultats(prefs) {
  // Un résumé par favori (forme, dernier résultat, prochain rendez-vous) ; le toucher ouvre son détail dans Résultats.
  if (!prefs.suivis.length) return h('p', { class: 'aide marge', texte: 'Les résultats de vos suivis apparaîtront ici.' });
  const resumes = resumesFavoris(prefs.suivis);
  return h('div', {}, [h('ul', { class: 'resumes' }, resumes),
    h('a', { href: '#favori-tous', class: 'lien-suite' }, [prefs.suivis.length > resumes.length ? `Mes ${prefs.suivis.length} favoris` : 'Tous mes favoris', icone('suite', 16)])]);
}

function blocPres(evts, prefs) {
  const m = ETAT.maintenant;
  // jour de la semaine à Paris (0 = dimanche) ; le dimanche, « ce week-end » = samedi-dimanche en cours
  const jour = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].indexOf(new Intl.DateTimeFormat('en-US', { timeZone: 'Europe/Paris', weekday: 'short' }).format(m));
  const samedi = new Date(m.getTime() + (jour === 0 ? -1 : 6 - jour) * 864e5);
  const weekend = new Set([cleJour(samedi), cleJour(new Date(samedi.getTime() + 864e5))]);
  const villes = ETAT.index.villes.filter((v) => prefs.villes.includes(v.nom));
  const pres = (e) => {
    if (e.type === 'match') return cotesDansMesVilles(e).dom ? `À ${e.ville_domicile}` : matchPres(e);
    if (!e.en_france || !prefs.sports.includes(e.sport)) return null;
    const lieu = ETAT.index.villes.find((v) => v.nom === e.ville);
    if (lieu && villes.length) {
      const proche = villes.map((v) => ({ ville: v.nom, km: distanceKm(v, lieu) })).sort((a, b) => a.km - b.km)[0];
      return proche.km < 1 ? `En France · à ${proche.ville}` : `En France · ${texteDistance(proche)}`;
    }
    return 'En France';
  };
  const ceWeekend = evts.filter((e) => weekend.has(cleJour(date(e.debut))) && pres(e));
  const liste = ceWeekend.length ? ceWeekend : evts.filter((e) => pres(e)).slice(0, 3);
  if (!liste.length) return h('p', { class: 'aide marge', texte: `Aucun événement prévu ${texteRayon(prefs.rayon)} pour l’instant.` });
  return h('div', {}, [
    ceWeekend.length ? null : h('p', { class: 'aide marge', texte: 'Rien ce week-end. Les prochains près de chez vous :' }),
    h('ul', { class: 'lignes' }, liste.map((e) => ligneEvenement(e, { pour: pres(e), caseJour: true }))),
  ]);
}

function personnaliser(ctx) {
  const dessiner = () => {
    const p = ctx.prefs;
    return h('ul', { class: 'liste-perso' }, p.ordre.map((k, i) => {
      const on = !p.masques.includes(k);
      const deplacer = (d) => { const o = p.ordre.slice(); [o[i], o[i + d]] = [o[i + d], o[i]]; ctx.majPrefs({ ordre: o }); maj(); };
      return h('li', { class: 'perso' }, [
        h('span', { class: 'perso-nom' + (on ? '' : ' masque'), texte: TITRES[k] }),
        h('button', { type: 'button', class: 'bouton-icone cadre', 'aria-label': `Monter « ${TITRES[k]} »`, disabled: i === 0, onclick: () => deplacer(-1) }, icone('haut', 18)),
        h('button', { type: 'button', class: 'bouton-icone cadre', 'aria-label': `Descendre « ${TITRES[k]} »`, disabled: i === p.ordre.length - 1, onclick: () => deplacer(1) }, icone('bas', 18)),
        h('button', { type: 'button', class: 'bascule' + (on ? ' actif' : ''), 'aria-pressed': on ? 'true' : 'false', 'aria-label': `Afficher « ${TITRES[k]} »`,
          onclick: () => { ctx.majPrefs({ masques: on ? p.masques.concat(k) : p.masques.filter((x) => x !== k) }); maj(); }, texte: on ? 'Affiché' : 'Masqué' }),
      ]);
    }));
  };
  const zone = h('div', {}, dessiner());
  const maj = () => zone.replaceChildren(dessiner());
  ouvrirFeuille('Personnaliser l’accueil', h('div', {}, [h('p', { class: 'aide', texte: 'Choisissez l’ordre des rubriques et celles à afficher.' }), zone]));
}

export function rendre(ctx) {
  const p = ctx.prefs;
  const evts = tousLesEvenements().filter(estAVenir);
  const fabriques = { auj: () => blocAujourdhui(evts), rdv: () => blocRendezVous(evts, p), res: () => blocResultats(p), pres: () => blocPres(evts, p) };
  const blocs = p.ordre.filter((k) => BLOCS.includes(k) && !p.masques.includes(k)).map((k) =>
    h('section', { class: 'bloc bloc-' + k, 'aria-label': TITRES[k] }, [
      k === 'auj' ? h('h2', { class: 'bandeau bandeau-titre', texte: TITRES[k] }) : titre2(TITRES[k]),
      fabriques[k](),
    ]));
  const contenu = h('div', {}, [
    ...(blocs.length ? blocs : [vide('Toutes les rubriques sont masquées.')]),
    h('button', { type: 'button', class: 'bouton-cadre centre', onclick: () => personnaliser(ctx) }, [icone('reglages', 18), h('span', { texte: 'Personnaliser l’accueil' })]),
  ]);
  return { titre: 'Accueil', surTitre: 'JayClem Sports · ' + p.villes.join(' · '), contenu };
}
