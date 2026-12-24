// Partager et installer : la fenêtre de partage du téléphone, et comment mettre l'appli sur l'écran d'accueil.
import { h, icone } from '../outils.js';
import { ACTIONS, titre2 } from '../composants.js';

/** La fenêtre de partage du téléphone, sinon l'adresse est copiée. Seuls un titre et une adresse partent, jamais les favoris. */
export async function partager(titre, url) {
  try {
    if (navigator.share) { await navigator.share({ title: titre, url }); return; }
    await navigator.clipboard.writeText(url);
    ACTIONS.annoncer('Adresse copiée : vous pouvez la coller dans un message.');
  } catch (e) {
    if (e.name !== 'AbortError') ACTIONS.annoncer('Partage impossible sur cet appareil.');
  }
}

// ---- Installer ----
let invitation = null;            // Chrome et Edge (Android, ordinateur) préviennent quand l'appli peut s'installer d'un toucher
let quandChange = () => {};
export const surveillerInstallation = (fn) => { quandChange = fn; };
window.addEventListener('beforeinstallprompt', (e) => { invitation = e; quandChange(); });
window.addEventListener('appinstalled', () => { invitation = null; quandChange(); });

const IPHONE = 'standalone' in navigator && /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1;
const installee = () => navigator.standalone === true || window.matchMedia('(display-mode: standalone)').matches;
/** Sur iPhone, Safari et l'appli installée ne partagent pas leur mémoire : mieux vaut installer avant de choisir ses favoris. */
export const installerDabord = () => IPHONE && !installee();

export function blocInstaller() {
  if (installee()) return null;
  const etapes = (l) => h('ol', { class: 'etapes-installer' }, l.map((texte) => h('li', { texte })));
  let corps;
  if (IPHONE) {
    corps = [etapes(['Ouvrez cette page dans Safari.', 'Touchez le bouton Partager (un carré avec une flèche). S’il est caché, touchez d’abord « ••• ».', 'Choisissez « Sur l’écran d’accueil », puis « Ajouter ».']),
      h('p', { class: 'aide', texte: 'Choisissez ensuite vos favoris dans l’appli installée : ceux choisis dans Safari ne suivent pas.' })];
  } else if (invitation) {
    corps = [h('p', { class: 'aide', texte: 'Elle s’ouvre ensuite comme une appli, avec son icône.' }),
      h('div', { class: 'ajouts' }, h('button', { type: 'button', class: 'bouton-cadre', onclick: () => { const i = invitation; invitation = null; i.prompt().catch(() => {}); i.userChoice.catch(() => {}).then(() => quandChange()); } },
        [icone('plus', 20), h('span', { texte: 'Installer l’appli' })]))];
  } else {
    corps = [etapes(['Ouvrez cette page dans Chrome (ou Edge sur ordinateur).', 'Ouvrez le menu du navigateur (⋮).', 'Choisissez « Installer l’application » ou « Ajouter à l’écran d’accueil ».'])];
  }
  return h('section', { class: 'bloc installer' }, [titre2('Installer l’appli'), ...corps]);
}

export const blocPartager = () => h('section', { class: 'bloc' }, [titre2('Partager l’appli'),
  h('p', { class: 'aide', texte: 'Gratuite et sans compte. Seule l’adresse est envoyée, jamais vos favoris.' }),
  h('div', { class: 'ajouts' }, h('button', { type: 'button', class: 'bouton-cadre', onclick: () => partager('JayClem Sports', location.origin + location.pathname), texte: 'Envoyer à un ami' }))]);

export const blocAPropos = () => h('section', { class: 'bloc' }, [titre2('À propos'),
  h('p', { class: 'aide', texte: 'Appli personnelle et gratuite, sans publicité, sans lien officiel avec les clubs, les fédérations ni les chaînes. Horaires et chaînes peuvent changer. Site hébergé par GitHub.' })]);
