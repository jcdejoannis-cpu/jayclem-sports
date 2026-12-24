// Service worker : l'appli s'ouvre même sans réseau.
// - Fichiers de l'appli : servis depuis le cache (changer VERSION à chaque mise à jour du code).
// - Données (data/) : toujours les plus récentes ; la version en cache ne sert que sans réseau, ou s'il est trop lent.
// Sécurité : seules les requêtes GET vers ce site sont gérées ; rien d'autre n'est mis en cache.
const VERSION = 'jayclem-v26';
const DONNEES = 'jayclem-donnees';
const ATTENTE_RESEAU = 2500;  // millisecondes avant de montrer la version en cache
let lentJusqua = 0;           // réseau trop lent : pendant 30 s, les autres fichiers viennent du cache sans attendre
const APPLI = [
    './',
    './index.html',
    './styles.css',
    './manifest.json',
    './icones/elan-192.png',
    './icones/elan-512.png',
    './icones/elan-android-512.png',
    './icones/elan-apple-180.png',
    './icones/elan-favicon-32.png',
    './js/app.js',
    './js/composants.js',
    './js/donnees.js',
    './js/icones.js',
    './js/logo.js',
    './js/modele.js',
    './js/outils.js',
    './js/pays.js',
    './js/preferences.js',
    './js/vues/agenda.js',
    './js/vues/classements.js',
    './js/vues/fiches.js',
    './js/vues/filtres.js',
    './js/vues/partage.js',
    './js/vues/recherche.js',
    './js/vues/programme.js',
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
      if (!enCache) return reseau;
      ev.waitUntil(reseau.catch(() => {}));  // même trop tard, la réponse servira à la prochaine ouverture
      let recu = false;
      return Promise.race([
        reseau.then((rep) => { recu = true; return rep.ok ? rep : enCache; }, () => { recu = true; return enCache; }),
        new Promise((fin) => {
          setTimeout(() => { if (!recu) lentJusqua = Date.now() + 30000; fin(enCache); }, Date.now() < lentJusqua ? 0 : ATTENTE_RESEAU);
        }),
      ]);
    }));
    return;
  }
  if (req.mode === 'navigate') {
    ev.respondWith(fetch(req).catch(() => caches.match('./index.html')));
    return;
  }
  ev.respondWith(caches.match(req).then((r) => r || fetch(req)));
});
