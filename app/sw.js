// Service worker : l'appli s'ouvre même sans réseau.
// - Fichiers de l'appli : servis depuis le cache (changer VERSION à chaque mise à jour du code).
// - Données (data/) : la version en cache s'affiche tout de suite, puis est mise à jour en arrière-plan.
// Sécurité : seules les requêtes GET vers ce site sont gérées ; rien d'autre n'est mis en cache.
const VERSION = 'jayclem-v14';
const DONNEES = 'jayclem-donnees';
const APPLI = [
    './',
    './index.html',
    './styles.css',
    './manifest.json',
    './icones/apple-touch-icon.png',
    './icones/favicon-32.png',
    './icones/icone-192.png',
    './icones/icone-512.png',
    './js/app.js',
    './js/composants.js',
    './js/donnees.js',
    './js/geo.js',
    './js/icones.js',
    './js/modele.js',
    './js/outils.js',
    './js/preferences.js',
    './js/vues/accueil.js',
    './js/vues/agenda.js',
    './js/vues/bienvenue.js',
    './js/vues/choisir.js',
    './js/vues/fiches.js',
    './js/vues/filtres.js',
    './js/vues/resultats.js',
    './js/vues/suivis.js',
    './polices/OFL.txt',
    './polices/barlow-400.woff2',
    './polices/barlow-500.woff2',
    './polices/barlow-600.woff2',
    './polices/barlow-700.woff2',
    './polices/barlow-condensed-600.woff2',
    './polices/barlow-condensed-700.woff2',
    './polices/barlow-condensed-800.woff2',
];

self.addEventListener('install', (ev) => {
  ev.waitUntil(caches.open(VERSION).then((c) => c.addAll(APPLI)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (ev) => {
  ev.waitUntil(caches.keys().then((cles) => Promise.all(cles.filter((k) => k !== VERSION && k !== DONNEES).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', (ev) => {
  const req = ev.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.endsWith('.ics')) return;  // « Ajouter à mon agenda » : toujours le fichier du jour, jamais gardé
  if (url.pathname.includes('/data/')) {
    ev.respondWith(caches.open(DONNEES).then(async (cache) => {
      const enCache = await cache.match(req);
      const reseau = fetch(req).then((rep) => { if (rep.ok) cache.put(req, rep.clone()); return rep; });
      if (enCache) { ev.waitUntil(reseau.catch(() => {})); return enCache; }
      return reseau;
    }));
    return;
  }
  if (req.mode === 'navigate') {
    ev.respondWith(fetch(req).catch(() => caches.match('./index.html')));
    return;
  }
  ev.respondWith(caches.match(req).then((r) => r || fetch(req)));
});
