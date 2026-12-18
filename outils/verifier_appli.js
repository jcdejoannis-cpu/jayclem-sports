// Vérification automatique de l'appli dans un vrai navigateur (Playwright).
// Lancer depuis la racine du projet :  node outils/verifier_appli.js
// (sert app/ sur http://localhost:8123, puis contrôle chaque écran sur iPhone, Android et ordinateur).
const { chromium, devices } = require('playwright');
const http = require('http');
const fs = require('fs');
const path = require('path');

const RACINE = path.join(__dirname, '..', 'app');
const PORT = 8123;
const BASE = `http://localhost:${PORT}/`;
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.woff2': 'font/woff2', '.txt': 'text/plain' };
const CLE = 'jayclem.preferences.v1';
const PREFS = { bienvenueFaite: true, villes: ['Gap', 'Paris'], sports: ['hockey', 'hand', 'foot', 'ski', 'cyclisme', 'f1'],
  suivis: ['hockey:rapaces-de-gap', 'edf-foot-h', 'edf-rugby-h', 'edf-ski-f', 'ski:camille-roussel', 'comp:f1'] };

let echecs = 0;
const ok = (cond, msg) => { console.log((cond ? '  ok   ' : '  ÉCHEC ') + msg); if (!cond) echecs += 1; };

function serveur() {
  return http.createServer((req, res) => {
    const chemin = path.normalize(decodeURIComponent(new URL(req.url, BASE).pathname)).replace(/^([/\\])+/, '');
    const fichier = path.join(RACINE, chemin || 'index.html');
    if (!fichier.startsWith(RACINE) || !fs.existsSync(fichier) || fs.statSync(fichier).isDirectory()) {
      const index = path.join(RACINE, 'index.html');
      if (chemin === '' && fs.existsSync(index)) { res.writeHead(200, { 'content-type': 'text/html' }); res.end(fs.readFileSync(index)); return; }
      res.writeHead(404); res.end(); return;
    }
    res.writeHead(200, { 'content-type': TYPES[path.extname(fichier)] || 'application/octet-stream' });
    res.end(fs.readFileSync(fichier));
  }).listen(PORT);
}

async function page(navigateur, options, prefs) {
  const ctx = await navigateur.newContext(options);
  if (prefs !== undefined) await ctx.addInitScript(([cle, p]) => { if (!sessionStorage.getItem('init')) { localStorage.setItem(cle, typeof p === 'string' ? p : JSON.stringify(p)); sessionStorage.setItem('init', '1'); } }, [CLE, prefs]);
  const p = await ctx.newPage();
  p.erreurs = [];
  p.requetes = [];
  p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') p.erreurs.push(m.text()); });
  p.on('pageerror', (e) => p.erreurs.push(e.message));
  p.on('request', (r) => p.requetes.push(r.url()));
  return p;
}

const attendre = (p) => p.waitForTimeout(600);

(async () => {
  const srv = serveur();
  const nav = await chromium.launch();

  console.log('1. Le code ne contient aucune fonction dangereuse');
  const sources = fs.readdirSync(path.join(RACINE, 'js'), { recursive: true }).filter((f) => f.endsWith('.js'))
    .map((f) => fs.readFileSync(path.join(RACINE, 'js', f), 'utf8')).join('\n') + fs.readFileSync(path.join(RACINE, 'sw.js'), 'utf8');
  const code = sources.replace(/(^|\s)\/\/.*$/gm, '$1').replace(/\/\*[\s\S]*?\*\//g, ''); // sans les commentaires
  ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function/.test(code), 'ni innerHTML, ni eval, ni new Function');
  ok(!/onclick=|style=/.test(fs.readFileSync(path.join(RACINE, 'index.html'), 'utf8')), 'aucun gestionnaire ni style écrit dans index.html');
  const sw = fs.readFileSync(path.join(RACINE, 'sw.js'), 'utf8');
  const listes = ['js', 'polices', 'icones'].flatMap((d) => fs.readdirSync(path.join(RACINE, d), { recursive: true }).filter((f) => fs.statSync(path.join(RACINE, d, f)).isFile()).map((f) => `./${d}/${f}`));
  ok(listes.every((f) => sw.includes(`'${f}'`)), 'le service worker met en cache tous les fichiers de l’appli (hors ligne)');

  for (const [nom, options] of [['iPhone', devices['iPhone 13']], ['Android', devices['Pixel 7']], ['Ordinateur', { viewport: { width: 1280, height: 800 } }]]) {
    console.log(`2. Tous les écrans (${nom})`);
    const p = await page(nav, options, PREFS);
    for (const ecran of ['accueil', 'agenda', 'resultats', 'suivis', 'competition-f1', 'competition-magnus', 'equipe-hockey:rapaces-de-gap',
      'equipe-edf-ski-f', 'equipe-edf-foot-h', 'athlete-ski:camille-roussel', 'epreuve-f1:2027-7',
      'equipe-edf-moto-m', 'equipe-edf-motocross-m', 'epreuve-tsdb:8101', 'epreuve-tsdb:8001', 'competition-mxgp', 'competition-elite_mx1']) {
      await p.goto(BASE + '#' + ecran); await attendre(p);
      const titre = await p.locator('h1').first().textContent();
      ok(titre && !/introuvable/i.test(titre), `#${ecran} s'affiche (« ${titre.trim()} »)`);
    }
    ok(p.erreurs.length === 0, 'aucune erreur ni ressource bloquée par la politique de sécurité' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    ok(p.requetes.every((u) => u.startsWith(BASE)), 'aucune requête vers un autre site');
    await p.context().close();
  }

  console.log('3. Liens externes et chaînes TV');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    await p.goto(BASE + '#agenda'); await attendre(p);
    const liens = await p.locator('a[target="_blank"]').evaluateAll((as) => as.map((a) => ({ href: a.href, rel: a.rel })));
    ok(liens.length > 0, `${liens.length} liens « Regarder » trouvés`);
    ok(liens.every((l) => l.href.startsWith('https://') && /noopener/.test(l.rel) && /noreferrer/.test(l.rel)), 'tous en https, avec noopener noreferrer');
    ok(await p.getByText('Gratuit').count() > 0 && await p.getByText('Payant').count() > 0, 'pastilles Gratuit / Payant écrites en texte');
    await p.getByRole('button', { name: 'Voir l’agenda', exact: false }).first().click().catch(() => {});
    await attendre(p);
    ok(p.erreurs.length === 0, '« Voir le mois suivant » sans erreur');
    await p.context().close();
  }

  console.log('4. Préférences piégées dans le localStorage');
  for (const piege of ['{"villes":["<img src=x onerror=alert(1)>"],"suivis":["<script>alert(1)</script>",{"a":1}],"sports":"foot","theme":"rose","bienvenueFaite":"oui"}',
    'pas du json', '[1,2,3]', JSON.stringify({ suivis: Array(5000).fill('foot:x'), villes: Array(50).fill('Gap'), bienvenueFaite: true })]) {
    const p = await page(nav, devices['iPhone 13'], piege);
    let alerte = false;
    p.on('dialog', (d) => { alerte = true; d.dismiss(); });
    await p.goto(BASE + '#accueil'); await attendre(p);
    const html = await p.content();
    ok(!alerte && !html.includes('<img src=x') && !html.includes('<script>alert') && p.erreurs.length === 0, `valeur piégée ignorée sans plantage (${piege.slice(0, 30)}…)`);
    const lu = await p.evaluate((c) => localStorage.getItem(c), CLE);
    await p.context().close();
    void lu;
  }

  console.log('5. Lien partagé, retour et premier lancement');
  {
    const p = await page(nav, devices['Pixel 7']);
    await p.goto(BASE); await attendre(p);
    ok(await p.getByText('Étape 1 sur 3').count() === 1, 'premier lancement : écran « Mes villes »');
    await p.getByRole('link', { name: 'Suivant' }).click(); await attendre(p);
    await p.getByRole('button', { name: 'Rugby' }).click(); await attendre(p);
    await p.getByRole('link', { name: 'Suivant' }).click(); await attendre(p);
    await p.getByRole('checkbox', { name: /^XV de France Rugby/ }).click(); await attendre(p);
    await p.getByRole('button', { name: 'C’est parti' }).click(); await attendre(p);
    ok(await p.locator('h1').first().textContent() === 'Accueil', 'puis l’Accueil');
    await p.reload(); await attendre(p);
    const prefs = await p.evaluate((c) => JSON.parse(localStorage.getItem(c)), CLE);
    ok(prefs.suivis.includes('edf-rugby-h') && prefs.sports.includes('rugby') && prefs.bienvenueFaite === true, 'choix gardés après réouverture');
    await p.goto(BASE + '#competition-f1'); await attendre(p);
    await p.getByRole('button', { name: 'Classement' }).click(); await attendre(p);
    ok(await p.locator('table').count() > 0, 'lien partagé #competition-f1 : fiche et classement');
    await p.goBack(); await attendre(p);
    ok(await p.locator('h1').first().textContent() === 'Accueil', 'bouton retour du téléphone');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6. GPS : la position ne quitte pas le téléphone');
  for (const [ville, coords] of [['Paris', { latitude: 48.86, longitude: 2.35 }], ['Gap', { latitude: 44.56, longitude: 6.08 }]]) {
    const p = await page(nav, { ...devices['iPhone 13'], geolocation: coords, permissions: ['geolocation'] }, { ...PREFS, villes: ['Lyon'] });
    await p.goto(BASE + '#suivis'); await attendre(p);
    p.requetes.length = 0;
    await p.getByRole('button', { name: 'Ville', exact: true }).click();
    await p.getByRole('button', { name: 'Me localiser' }).click(); await attendre(p);
    const villes = await p.evaluate((c) => JSON.parse(localStorage.getItem(c)).villes, CLE);
    ok(villes.includes(ville), `position simulée → ville trouvée : ${ville}`);
    ok(!p.requetes.some((u) => /48\.8|2\.35|44\.5|6\.08|lat|lon/.test(u)), 'aucune coordonnée envoyée sur le réseau');
    ok(!JSON.stringify(await p.evaluate(() => ({ ...localStorage }))).match(/48\.8|44\.5/), 'aucune coordonnée enregistrée');
    await p.context().close();
  }
  {
    const p = await page(nav, { ...devices['iPhone 13'], permissions: [] }, PREFS);
    await p.goto(BASE + '#suivis'); await attendre(p);
    await p.getByRole('button', { name: 'Ville', exact: true }).click();
    await p.getByRole('button', { name: 'Me localiser' }).click(); await p.waitForTimeout(1500);
    ok(await p.getByText(/refusée/).count() === 1, 'localisation refusée : message clair, l’appli continue');
    await p.context().close();
  }

  console.log('6 bis. Près de chez moi, rayon et ville principale');
  {
    // Avec Embrun seule : un match de Gap (33 km) ou de Briançon (30 km) « près de chez moi » vient forcément du rayon.
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, villes: ['Embrun'], suivis: [] });
    await p.goto(BASE + '#accueil'); await attendre(p);
    const pres = p.locator('section.bloc-pres');
    ok(await pres.getByText(/^À (Gap|Briançon) · à \d+ km d’Embrun$/).count() > 0, 'rayon par défaut 60 km : les matchs de Gap ou Briançon apparaissent près d’Embrun');
    await p.goto(BASE + '#suivis'); await attendre(p);
    await p.getByRole('group', { name: 'Rayon autour de mes villes' }).getByRole('button', { name: 'Ma ville' }).click(); await attendre(p);
    ok((await p.evaluate((c) => JSON.parse(localStorage.getItem(c)).rayon, CLE)) === 0, 'rayon « Ma ville » enregistré');
    await p.goto(BASE + '#accueil'); await attendre(p);
    ok(await p.locator('section.bloc-pres').getByText(/km d’Embrun/).count() === 0, 'rayon « Ma ville » : plus de match des villes voisines');
    await p.context().close();
  }
  {
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, villes: ['Gap', 'Paris'], rayon: 999 });
    await p.goto(BASE + '#suivis'); await attendre(p);
    ok((await p.evaluate((c) => JSON.parse(localStorage.getItem(c) || '{}').rayon, CLE)) === 999
      && await p.getByRole('group', { name: 'Rayon autour de mes villes' }).getByRole('button', { name: '60 km' }).getAttribute('aria-pressed') === 'true',
    'rayon invalide dans le stockage : ignoré, 60 km par défaut');
    await p.getByRole('button', { name: 'Faire de Paris ma ville principale' }).click(); await attendre(p);
    ok(JSON.stringify(await p.evaluate((c) => JSON.parse(localStorage.getItem(c)).villes, CLE)) === '["Paris","Gap"]', 'bouton « Principale » : Paris passe en premier');
    ok((await p.locator('h1, .sur-titre').allTextContents()).join(' ').length > 0 && p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 ter. Clubs locaux : liens vers leurs pages, clubs près de chez moi');
  {
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, villes: ['Gap'] });
    p.on('request', (r) => p.requetes.push(r.url()));
    await p.goto(BASE + '#equipe-hand%3Agap-handball'); await attendre(p);
    ok(await p.getByText('Draguignan Var Handball').count() > 0, 'fiche Gap Handball : le match contre Draguignan est à venir');
    const club = p.locator('section.bloc-club');
    ok(await club.getByRole('heading', { name: 'Voir les actus du club' }).count() === 1, 'fiche équipe : bloc « Voir les actus du club »');
    const liens = await club.locator('a').evaluateAll((as) => as.map((a) => [a.href, a.target, a.rel]));
    ok(liens.length === 4 && liens.every(([u, t, r]) => u.startsWith('https://') && t === '_blank' && r === 'noopener noreferrer'),
      'liens du club : 4 liens https, nouvel onglet, sans transmettre la page d’origine');
    ok(!p.requetes.some((u) => /facebook|instagram|youtube/.test(u)), 'aucune page de réseau social chargée par l’appli');
    await p.goto(BASE + '#suivis'); await attendre(p);
    const pres = p.locator('section.bloc', { has: p.getByRole('heading', { name: 'Clubs près de chez moi' }) });
    ok(await pres.getByText('Gap Handball', { exact: true }).count() === 1 && await pres.getByText('Handball Club Embrun').count() === 1,
      'Mes suivis : Gap Handball et le club d’Embrun (à 35 km) sont dans « Clubs près de chez moi »');
    await pres.getByText('Gap Handball', { exact: true }).click(); await attendre(p);
    ok(p.url().endsWith('#equipe-hand%3Agap-handball'), 'un club local mène à la fiche de son équipe');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }
  {
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, villes: ['Paris'] });
    await p.goto(BASE + '#suivis'); await attendre(p);
    ok(await p.getByText('Aucun club local connu autour de vos villes pour l’instant.').count() === 1, 'loin des clubs connus : message simple');
    await p.context().close();
  }

  console.log('6 quater. Accès et saisies : rien de personnel ne quitte le téléphone, adresses et saisies piégées sans effet');
  {
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, villes: ['Gap', 'Embrun'] });
    const requetes = [];
    p.on('request', (r) => requetes.push({ url: r.url(), methode: r.method() }));
    const plantages = [];
    p.on('pageerror', (e) => plantages.push(String(e)));
    for (const ecran of ['#accueil', '#agenda', '#resultats', '#equipe-hand%3Agap-handball', '#competition-f1', '#suivis']) {
      await p.goto(BASE + ecran); await attendre(p);
    }
    await p.getByRole('button', { name: 'Ville', exact: true }).click();
    const champ = p.locator('input[type=search]');
    await champ.fill('x'.repeat(200));
    ok((await champ.inputValue()).length <= 40, 'recherche : une saisie de 200 caractères est coupée à 40');
    await champ.fill('Embr'); await p.waitForTimeout(300);
    const autorises = /^\/(|index\.html|styles\.css|manifest\.json|sw\.js|js\/[a-z/]+\.js|polices\/[\w.-]+|icones\/[\w.-]+|data\/[a-z0-9_/-]+\.json)$/;
    const hors = requetes.filter((r) => { const u = new URL(r.url); return u.origin !== new URL(BASE).origin || r.methode !== 'GET' || !autorises.test(u.pathname) || u.search; });
    ok(requetes.length > 0 && hors.length === 0, 'toutes les requêtes sont des lectures (GET) des fichiers de l’appli, sur le même site' + (hors.length ? ' : ' + hors.map((r) => r.methode + ' ' + r.url).join(', ') : ''));
    ok(!requetes.some((r) => /gap|embrun|rapaces|embr/i.test(new URL(r.url).pathname.replace(/^\/data\/.*$/, '') + new URL(r.url).search)),
      'aucune préférence ni saisie dans une adresse envoyée');
    await p.goto(BASE + '#equipe-<img src=x onerror=window.__pirate=1>'); await attendre(p);
    ok(await p.evaluate(() => window.__pirate === undefined && !document.querySelector('img[src="x"]')), 'adresse piégée (#equipe-<img …>) : rien n’est exécuté ni inséré');
    await p.goto(BASE + '#%E0%A4%A'); await attendre(p);
    ok(plantages.length === 0 && await p.locator('h1').count() > 0, 'adresse mal formée (#%E0%A4%A) : pas de plantage, l’appli s’affiche' + (plantages.length ? ' : ' + plantages.join(' | ') : ''));
    await p.context().close();
  }

  console.log('7. Mode hors ligne et installation');
  {
    const ctx = await nav.newContext(devices['iPhone 13']);
    await ctx.addInitScript(([c, p]) => localStorage.setItem(c, JSON.stringify(p)), [CLE, PREFS]);
    const p = await ctx.newPage();
    await p.goto(BASE + '#agenda');
    await p.evaluate(() => navigator.serviceWorker.ready);
    await p.reload(); await attendre(p);
    await ctx.setOffline(true);
    await p.reload(); await attendre(p);
    ok(await p.locator('.ligne').count() > 0, 'l’agenda s’affiche sans réseau');
    await ctx.setOffline(false);
    const manifeste = JSON.parse(fs.readFileSync(path.join(RACINE, 'manifest.json'), 'utf8'));
    ok(manifeste.name === 'JayClem Sports' && manifeste.short_name === 'JayClem' && manifeste.display === 'standalone'
      && manifeste.icons.some((i) => i.sizes === '512x512') && manifeste.icons.some((i) => i.sizes === '192x192'), 'manifest installable (nom, icônes 192 et 512, plein écran)');
    await ctx.close();
  }

  await nav.close();
  srv.close();
  console.log(echecs ? `\n${echecs} vérification(s) en échec.` : '\nToutes les vérifications sont passées.');
  process.exit(echecs ? 1 : 0);
})();
