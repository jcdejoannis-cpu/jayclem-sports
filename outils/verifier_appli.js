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
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.woff2': 'font/woff2', '.txt': 'text/plain', '.ics': 'text/calendar' };
const CLE = 'jayclem.preferences.v1';
const PREFS = { bienvenueFaite: true,
  suivis: ['hockey:rapaces-de-gap', 'edf-foot-h', 'edf-rugby-h', 'edf-biathlon-f', 'biathlon:camille-roussel', 'comp:f1'] };

const DATE_DU_TEST = '2026-12-19T12:00:00Z';
let echecs = 0;
const ok = (cond, msg) => { console.log((cond ? '  ok   ' : '  ÉCHEC ') + msg); if (!cond) echecs += 1; };

const SERVEUR = { genere: null, retard: 0 };  // pour jouer « une semaine plus tard » et « réseau très lent » (partie 7)
function serveur() {
  return http.createServer((req, res) => {
    const chemin = path.normalize(decodeURIComponent(new URL(req.url, BASE).pathname)).replace(/^([/\\])+/, '');
    const fichier = path.join(RACINE, chemin || 'index.html');
    if (!fichier.startsWith(RACINE) || !fs.existsSync(fichier) || fs.statSync(fichier).isDirectory()) {
      const index = path.join(RACINE, 'index.html');
      if (chemin === '' && fs.existsSync(index)) { res.writeHead(200, { 'content-type': 'text/html' }); res.end(fs.readFileSync(index)); return; }
      res.writeHead(404); res.end(); return;
    }
    let corps = fs.readFileSync(fichier);
    if (SERVEUR.genere && chemin === 'data/index.json') corps = JSON.stringify({ ...JSON.parse(corps), genere_le: SERVEUR.genere });
    setTimeout(() => {
      res.writeHead(200, { 'content-type': TYPES[path.extname(fichier)] || 'application/octet-stream' });
      res.end(corps);
    }, chemin.startsWith('data/') ? SERVEUR.retard : 0);
  }).listen(PORT);
}

async function page(navigateur, options, prefs) {
  const ctx = await navigateur.newContext(options);
  await ctx.clock.setFixedTime(new Date(DATE_DU_TEST));  // les fausses données sont datées de la semaine du 19/12/2026 : on fige l'horloge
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
/** « + » → un sport, une famille ou « Tous les sports ». */
const voir = async (p, nom) => {
  await p.getByRole('button', { name: 'Voir autre chose', exact: true }).click(); await attendre(p);
  await p.locator('.autre-chose').getByRole('button', { name: nom, exact: true }).click(); await attendre(p);
};
const afficher = async (p, nom) => { if (nom === 'Mes favoris') { await p.locator('.puce-favoris').click(); await attendre(p); } else await voir(p, nom); };
const filtrer = async (p, ...noms) => {  // ouvre la fenêtre « Filtrer », touche les boutons demandés, puis la ferme
  await p.getByRole('button', { name: 'Filtrer', exact: true }).click(); await attendre(p);
  for (const nom of noms) { await p.locator('.zone-filtres').getByRole('button', { name: nom, exact: typeof nom === 'string' }).first().click(); await attendre(p); }
  await p.getByRole('button', { name: 'Voir la liste' }).click(); await attendre(p);
};
const lirePrefs = (p) => p.evaluate((c) => JSON.parse(localStorage.getItem(c)), CLE);

(async () => {
  const srv = serveur();
  const nav = await chromium.launch();

  console.log('1. Le code ne contient aucune fonction dangereuse');
  const sources = fs.readdirSync(path.join(RACINE, 'js'), { recursive: true }).filter((f) => f.endsWith('.js'))
    .map((f) => fs.readFileSync(path.join(RACINE, 'js', f), 'utf8')).join('\n') + fs.readFileSync(path.join(RACINE, 'sw.js'), 'utf8');
  const code = sources.replace(/(^|\s)\/\/.*$/gm, '$1').replace(/\/\*[\s\S]*?\*\//g, ''); // sans les commentaires
  ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function/.test(code), 'ni innerHTML, ni eval, ni new Function');
  ok(!/geolocation/.test(code), 'l’appli ne demande jamais la position du téléphone');
  ok(!/onclick=|style=/.test(fs.readFileSync(path.join(RACINE, 'index.html'), 'utf8')), 'aucun gestionnaire ni style écrit dans index.html');
  const sw = fs.readFileSync(path.join(RACINE, 'sw.js'), 'utf8');
  const listes = ['js', 'polices', 'icones'].flatMap((d) => fs.readdirSync(path.join(RACINE, d), { recursive: true }).filter((f) => fs.statSync(path.join(RACINE, d, f)).isFile()).map((f) => `./${d}/${f}`));
  const annonces = [...sw.matchAll(/'\.\/((?:js|polices|icones)\/[^']+)'/g)].map((m) => m[1]);
  ok(annonces.length > 20 && annonces.every((f) => fs.existsSync(path.join(RACINE, f))), 'et n’en annonce aucun qui n’existe plus');
  ok(listes.filter((f) => !['./icones/elan-partage.png', './icones/LICENCES.txt'].includes(f)).every((f) => sw.includes(`'${f}'`)), 'le service worker met en cache tous les fichiers de l’appli (hors ligne)');

  for (const [nom, options] of [['iPhone', devices['iPhone 13']], ['Android', devices['Pixel 7']], ['Ordinateur', { viewport: { width: 1280, height: 800 } }]]) {
    console.log(`2. Tous les écrans (${nom})`);
    const p = await page(nav, options, PREFS);
    for (const ecran of ['accueil', 'agenda', 'resultats', 'suivis', 'competition-f1', 'competition-magnus', 'equipe-hockey:rapaces-de-gap',
      'equipe-edf-biathlon-f', 'equipe-edf-foot-h', 'athlete-biathlon:camille-roussel', 'epreuve-f1:2027-7',
      'competition-ski_alpin_cdm', 'competition-vtt_cdm', 'competition-grands_tours', 'epreuve-fis:900101', 'epreuve-uci:r710101',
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
    await afficher(p, 'Tous les sports');
    const liens = await p.locator('a[target="_blank"]:not(.lien-agenda)').evaluateAll((as) => as.map((a) => ({ href: a.href, rel: a.rel })));
    ok(liens.length > 0, `${liens.length} liens vers les chaînes trouvés`);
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
    ok(await p.locator('h1').textContent() === 'Mes favoris' && await p.getByRole('heading', { name: 'Quelles équipes aimez-vous ?' }).count() === 1 && await p.locator('a.onglet').count() === 4, 'premier lancement : « Mes favoris », une seule question, les 4 onglets déjà là');
    const coche = (nom) => p.getByRole('checkbox', { name: nom });
    const champ = p.getByRole('searchbox');
    ok(await p.locator('.lignes-favoris li').count() === 9 && await p.getByText('Changer de ville').count() === 0, 'il propose des équipes de France et des compétitions, sans parler de ville');
    await champ.fill('gap'); await attendre(p);
    ok(await coche(/^Rapaces de Gap/).count() === 1 && await coche(/^Gap Handball/).count() === 1, 'chercher « gap » : les clubs de la ville');
    await champ.fill('hockey'); await attendre(p);
    ok(await coche(/Ligue Magnus/).count() === 1 && await coche(/^Rapaces de Gap/).count() === 1, 'chercher un sport : ses équipes et ses compétitions');
    await champ.fill(''); await attendre(p);
    const xv = coche(/^XV de France Rugby/).last();
    const avant = await xv.evaluate((x) => x.getBoundingClientRect().top);
    await xv.click(); await attendre(p);
    const apres = await xv.evaluate((x) => x.getBoundingClientRect().top);
    ok(await xv.getAttribute('aria-checked') === 'true' && await p.locator('.resume-favori').count() === 1 && Math.abs(avant - apres) < 2, `cœur touché : la carte s’ajoute au-dessus, l’idée reste sous le doigt (${Math.round(avant)} → ${Math.round(apres)})`);
    await champ.pressSequentially('roussel camille', { delay: 20 }); await attendre(p);
    ok(await champ.inputValue() === 'roussel camille' && await champ.evaluate((x) => x === document.activeElement) && await coche(/^Camille Roussel/).count() === 1, 'recherche unique : un athlète, mots dans le désordre, saisie jamais coupée');
    await coche(/^Camille Roussel/).focus(); await p.keyboard.press('Space'); await attendre(p);
    ok(await coche(/^Camille Roussel/).evaluate((x) => x === document.activeElement && x.getAttribute('aria-checked') === 'true'), 'au clavier : le cœur se remplit, la sélection reste en place');
    await champ.fill('<img src=x onerror=alert(1)>'); await attendre(p);
    ok(await p.getByText('Aucun résultat.').count() === 1 && await p.locator('main img').count() === 0, 'saisie piégée : aucun résultat, rien d’exécuté');
    await p.getByRole('button', { name: 'Effacer la recherche' }).click(); await attendre(p);
    ok(await p.locator('.resume-favori').count() === 2 && await champ.evaluate((x) => x === document.activeElement), 'recherche effacée : mes deux favoris ont leur carte');
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'aucun débordement en largeur');
    await p.locator('a.onglet', { hasText: 'Agenda' }).click(); await attendre(p);
    ok(await p.locator('h1').first().textContent() === 'Agenda' && await p.locator('.puce-favoris').getAttribute('aria-pressed') === 'true', 'puis l’Agenda, sur mes favoris');
    await p.goto(BASE + '#accueil'); await p.reload(); await attendre(p);
    const prefs = await lirePrefs(p);
    ok(await p.locator('h1').first().textContent() === 'Agenda' && prefs.suivis.includes('edf-rugby-h') && prefs.bienvenueFaite === true, 'à la réouverture : l’Agenda, choix gardés');
    ok(Object.keys(prefs).sort().join() === 'bienvenueFaite,programme,suivis,theme', 'sur le téléphone : seulement mes favoris, mon programme et le thème');
    await p.goto(BASE + '#bienvenue'); await attendre(p);
    ok(await p.locator('h1').textContent() === 'Mes favoris', 'ancienne adresse #bienvenue : mène à « Mes favoris »');
    await p.goto(BASE + '#agenda'); await attendre(p);
    await p.goto(BASE + '#competition-f1'); await attendre(p);
    await p.getByRole('button', { name: 'Classement' }).click(); await attendre(p);
    ok(await p.locator('table').count() > 0, 'lien partagé #competition-f1 : fiche et classement');
    const partages = await p.evaluate(async () => {
      const vus = [];
      Object.defineProperty(navigator, 'share', { configurable: true, value: async (x) => { vus.push(x); } });
      [...document.querySelectorAll('button')].find((b) => b.textContent === 'Partager cette fiche').click();
      await new Promise((r) => setTimeout(r, 50));
      return vus;
    });
    ok(partages.length === 1 && partages[0].url === BASE + '#competition-f1' && Object.keys(partages[0]).sort().join() === 'title,url', '« Partager cette fiche » : seulement le titre et l’adresse');
    await p.goBack(); await attendre(p);
    ok(await p.locator('h1').first().textContent() === 'Agenda', 'bouton retour du téléphone');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('5 bis. Recentrage sur les favoris (étape 17) : cœurs, Agenda, Résultats et Mes favoris');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    // Agenda : mes favoris d'abord, sans aucun filtre à l'écran
    await p.goto(BASE + '#agenda'); await attendre(p);
    const lignesFav = await p.locator('.ligne').count();
    ok(await p.getByRole('button', { name: 'Mes favoris', exact: true }).getAttribute('aria-pressed') === 'true' && lignesFav > 0, `Agenda : s’ouvre sur « Mes favoris » (${lignesFav} lignes)`);
    ok(await p.getByRole('button', { name: 'Filtrer' }).count() === 0 && await p.locator('header .filtres > *').count() === 1 && !/\bTou[st]\b/.test(await p.locator('header').innerText()), 'Agenda : une seule rangée en haut, sans filtre, sans « Tout » ni « Tous »');
    const justifiees = await p.locator('.ligne').evaluateAll((ls) => ls.every((l) => l.querySelector('.coeur.actif') || l.querySelector('.pour')));
    ok(justifiees, 'Agenda « Mes favoris » : chaque ligne a un cœur plein ou dit quel favori est concerné');
    await afficher(p, 'Tous les sports');
    ok(await p.locator('.ligne').evaluateAll((ls) => ls.some((l) => !l.querySelector('.coeur.actif') && !l.querySelector('.pour'))), `Agenda, « Tous les sports » : le reste est toujours accessible (${await p.locator('.ligne').count()} lignes)`);
    // Un cœur touché : favori enregistré, message ; retouché : retiré, « Annuler » le remet à sa place
    const vide = p.locator('main .coeur[aria-pressed="false"][data-coeur^="hand:"]').first();
    const id = await vide.getAttribute('data-coeur');
    await vide.click(); await attendre(p);
    ok((await lirePrefs(p)).suivis.includes(id) && await p.locator(`main .coeur.actif[data-coeur="${id}"]`).count() > 0, `cœur touché : ${id} est dans mes favoris`);
    ok(await p.getByText(/ajouté à mes favoris/).count() === 1, 'un message confirme l’ajout');
    await afficher(p, 'Mes favoris');
    ok(await p.locator(`main .coeur.actif[data-coeur="${id}"]`).count() > 0, 'ses matchs arrivent aussitôt dans l’Agenda « Mes favoris »');
    await p.goto(BASE + '#suivis'); await attendre(p);
    await p.getByRole('button', { name: 'Favori : Rapaces de Gap' }).first().click(); await attendre(p);
    ok(!(await lirePrefs(p)).suivis.includes('hockey:rapaces-de-gap'), 'Mes favoris : un cœur retouché retire le favori');
    await p.getByRole('button', { name: 'Annuler' }).click(); await attendre(p);
    ok((await lirePrefs(p)).suivis[0] === 'hockey:rapaces-de-gap', '« Annuler » le remet, à la même place');
    // Filtres rangés dans une fenêtre, rappelés sous les boutons
    await p.goto(BASE + '#agenda'); await attendre(p);
    await afficher(p, 'Tous les sports'); await filtrer(p, 'Femmes');
    ok(await p.locator('.filtres-actifs').getByText('Femmes').count() === 1, 'le filtre choisi est rappelé en haut de la liste');
    await p.getByRole('button', { name: 'Effacer' }).click(); await attendre(p);
    ok(await p.locator('.filtres-actifs').count() === 0, '« Effacer » retire les filtres');
    ok(await p.locator('.tv-note').count() === (await p.locator('.tv-courte.a-verifier').count() ? 1 : 0) && await p.locator('.tv-courte').count() > 0, 'Agenda : « à vérifier » une fois au plus, et seulement si une chaîne n’est pas confirmée');
    await p.goto(BASE + '#competition-mondial_hand'); await attendre(p);
    ok(await p.locator('.tv-note').count() === 0 && await p.locator('.tv-courte').count() > 0, 'chaînes toutes confirmées : pas de « à vérifier »');
    await p.goto(BASE + '#competition-monuments'); await attendre(p);
    ok(await p.locator('.tv-note').count() === 1, '« Programme TV à vérifier » une seule fois par page, seulement si une chaîne n’est pas confirmée');
    await p.goto(BASE + '#competition-cyclocross_cdm'); await attendre(p);
    ok(await p.locator('.tv-courte').getByText('certaines courses').count() > 0, 'chaîne qui ne montre qu’une partie de la compétition : « certaines courses »');
    await p.goto(BASE + '#agenda'); await attendre(p);
    // Étapes 24 et 31 : 4 onglets ; l'ancienne adresse de l'Accueil (encore celle des applis installées) ouvre l'Agenda
    await p.goto(BASE + '#accueil'); await attendre(p);
    ok((await p.locator('a.onglet').allTextContents()).map((t) => t.trim()).join('|') === 'Agenda|Programme|Résultats|Mes favoris', 'quatre onglets : Agenda, Programme, Résultats, Mes favoris');
    ok(await p.locator('h1').first().textContent() === 'Agenda' && await p.locator('a.onglet[aria-current="page"]').textContent() === 'Agenda' && await p.locator('.ligne').count() > 0, 'ancienne adresse #accueil : ouvre l’Agenda');
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'aucun débordement en largeur');
    // Une liste sans bandeau : chaque ligne porte sa date, et son heure quand elle est publiée
    ok(await p.locator('.bandeau, .jour').count() === 0 && await p.locator('.ligne').evaluateAll((l) => l.every((x) => x.querySelector('.case-jour').textContent.trim())), 'Agenda : une seule liste, une date dans chaque case');
    const cases = await p.evaluate(async () => {
      const m = await import(new URL('js/modele.js', document.baseURI));
      const f = (o, d) => new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', ...o }).format(new Date(d));
      const parId = new Map(m.tousLesEvenements().map((e) => [e.id, e]));
      return [...document.querySelectorAll('.ligne')].map((l) => {
        const bouton = l.querySelector('.bouton-voir'); const e = bouton && parId.get(bouton.dataset.voir);
        if (!e || e.type !== 'match' || e.debut.endsWith('T00:00:00Z')) return null;
        const jour = l.querySelector('.case-jour').textContent; const h = l.querySelector('.case-txt').textContent;
        return h === f({ hour: '2-digit', minute: '2-digit' }, e.debut) && (['auj.', 'ce soir'].includes(jour) || jour.includes(f({ day: 'numeric' }, e.debut)));
      }).filter((x) => x !== null);
    });
    ok(cases.length > 2 && cases.every(Boolean), `la date et l’heure de la case sont celles du match (${cases.length} matchs contrôlés)`);
    const rapaces = await p.locator('.ligne').evaluateAll((ls) => ls.map((l) => [[...l.querySelectorAll('.equipe')].map((x) => x.textContent).indexOf('Rapaces de Gap'), l.querySelector('.meta').textContent]).filter(([i]) => i >= 0));
    ok(rapaces.length > 0 && rapaces.every(([i, t]) => t.includes(i === 0 ? 'Domicile' : 'Extérieur')), `Domicile / Extérieur : selon mon équipe favorite (${rapaces.length} matchs des Rapaces)`);
    await p.goto(BASE + '#resultats'); await attendre(p);
    ok(await p.locator('.bandeau').count() === 0 && await p.locator('.ligne').evaluateAll((l) => l.length > 0 && l.every((x) => x.querySelector('.case-jour').textContent.trim())), 'Résultats : même liste, la date dans chaque case');
    // Le cœur garde la sélection au clavier
    await p.goto(BASE + '#competition-magnus'); await attendre(p);
    await p.locator('main .coeur').first().focus(); await p.keyboard.press('Enter'); await attendre(p);
    ok(await p.evaluate(() => document.activeElement.classList.contains('coeur')), 'au clavier, la sélection reste sur le cœur');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }
  console.log('5 ter. Un seul favori à la fois (étape 18)');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    const puce = (nom) => p.locator('.rangee').getByRole('button', { name: new RegExp(`^${nom}(, [^,]+)?$`) });  // « Rapaces de Gap, Hockey sur glace »
    await p.goto(BASE + '#agenda'); await attendre(p);
    ok(await p.locator('.rangee .puce').count() === PREFS.suivis.length + 1 && await puce('Mes favoris').getAttribute('aria-pressed') === 'true',
      `Agenda : « Mes favoris » et un bouton par favori (${await p.locator('.rangee .puce').count()})`);
    await puce('Rapaces de Gap').click(); await attendre(p);
    const lignes = await p.locator('.ligne').allTextContents();
    ok(lignes.length > 0 && lignes.every((t) => t.includes('Rapaces de Gap')), `Agenda des Rapaces : seulement leurs matchs (${lignes.length})`);
    ok(await p.getByRole('link', { name: 'Fiche : Rapaces de Gap' }).getAttribute('href') === '#equipe-hockey%3Arapaces-de-gap', 'un lien mène à la fiche du favori choisi');
    await p.locator('a.onglet', { hasText: 'Résultats' }).click(); await attendre(p);
    const res = await p.locator('.ligne').allTextContents();
    ok(await puce('Rapaces de Gap').getAttribute('aria-pressed') === 'true' && res.length > 0 && res.every((t) => t.includes('Rapaces de Gap')), `le choix suit dans les Résultats : seulement les Rapaces (${res.length})`);
    await puce('Camille Roussel').click(); await attendre(p);
    ok(await p.locator('.ligne').count() > 0 && await p.locator('.ligne').count() === await p.locator('.pour').filter({ hasText: /^Camille Roussel : \d+(er|e)$/ }).count(),
      'Résultats d’une athlète : sa place à chaque course');
    await puce('Championnat du monde de F1').click(); await attendre(p);
    ok(await p.locator('.ligne').count() > 0 && (await p.locator('.ligne .lien-comp').allTextContents()).every((t) => t.includes('F1')), 'Résultats d’une compétition favorite : rien d’autre');
    ok(await p.locator('.rangee .actif').evaluate((b) => { const r = b.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth; }), 'le favori choisi est visible dans la rangée');
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'aucun débordement en largeur');
    await puce('Rapaces de Gap').click(); await attendre(p);
    await p.locator('main .coeur.actif').first().click(); await attendre(p);
    ok(await puce('Mes favoris').getAttribute('aria-pressed') === 'true' && await puce('Rapaces de Gap').count() === 0 && await p.locator('.ligne').count() > 0, 'favori retiré pendant qu’il est choisi : retour à tous mes favoris');
    await p.getByRole('button', { name: 'Annuler' }).click(); await attendre(p);
    ok(await puce('Rapaces de Gap').count() === 1, '« Annuler » le remet dans la rangée');
    await puce('Mes favoris').focus(); await p.keyboard.press('Enter'); await attendre(p);
    ok(await p.evaluate(() => document.activeElement.dataset.favori === 'tous') && await puce('Mes favoris').getAttribute('aria-pressed') === 'true', 'au clavier : retour à « Mes favoris », la sélection reste en place');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
    const seul = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: ['hockey:rapaces-de-gap', 'foot:dijon'] });
    await seul.goto(BASE + '#agenda'); await attendre(seul);
    ok(await seul.locator('.rangee .puce').count() === 1 && await seul.locator('.ligne').count() > 0, 'un seul favori connu : pas de bouton en double');
    await seul.context().close();
    // Un favori ne doit jamais sembler absent (signalé par le propriétaire le 23/12) : dans « Mes favoris », chacun a au moins une ligne ou son nom.
    const q = await page(nav, devices['iPhone 13'], PREFS);
    for (const [route, onglet] of [['#agenda', 'Agenda'], ['#resultats', 'Résultats']]) {
      await q.goto(BASE + route); await attendre(q);
      await q.locator('.rangee [data-favori="tous"]').click(); await attendre(q);
      const corps = () => q.locator('.ligne-corps').evaluateAll((l) => l.map((x) => { const c = x.cloneNode(true); c.querySelectorAll('.pour').forEach((y) => y.remove()); return c.textContent; }));
      const tous = await corps();
      const nommes = (await q.locator('.autres-favoris p.aide').allTextContents()).join(' ');
      const manquants = [];
      for (const id of PREFS.suivis) {
        const b = q.locator(`.rangee [data-favori="${id}"]`);
        const nom = await b.getAttribute('aria-label').then((t) => t.replace(/, [^,]+$/, ''));  // sans le sport
        await b.click(); await attendre(q);
        const [premiere] = await corps();
        if (premiere ? !tous.includes(premiere) : !nommes.includes(nom)) manquants.push(nom);
      }
      ok(manquants.length === 0, `${onglet}, « Mes favoris » : chaque favori est visible` + (manquants.length ? ' ; absents : ' + manquants.join(', ') : ''));
    }
    // Un favori est encore choisi dans la rangée : en ajouter un autre ramène à tous mes favoris.
    await afficher(q, 'Tous les sports');
    await q.locator('main .coeur:not(.actif)').first().click(); await attendre(q);
    await afficher(q, 'Mes favoris');
    ok((await lirePrefs(q)).suivis.length === PREFS.suivis.length + 1 && await q.locator('.rangee [data-favori="tous"]').getAttribute('aria-pressed') === 'true', 'favori ajouté : la liste revient sur tous mes favoris');
    const n = (await lirePrefs(q)).suivis.length;
    ok(q.erreurs.length === 0 && await q.locator('.rangee .puce').count() === n + 1, 'et il a aussitôt son bouton dans la rangée');
    await q.context().close();
    const douze = ['hockey', 'hand', 'foot', 'rugby'].flatMap((x) => [`edf-${x}-h`, `edf-${x}-f`]).concat('hockey:rapaces-de-gap', 'comp:f1', 'biathlon:camille-roussel', 'edf-biathlon-f');
    const d = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: douze });
    await d.goto(BASE + '#suivis'); await attendre(d);
    ok(await d.locator('.resume-favori').count() === 12, `Mes favoris : une carte pour chacun des 12 favoris (${await d.locator('.resume-favori').count()})`);
    await d.context().close();
  }
  {
    // Anciens réglages (accueil personnalisé, ville, rayon) : lus sans erreur ; la ville est effacée du téléphone, aucun favori n'est perdu.
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, villes: ['Gap', 'Embrun'], rayon: 60, sports: ['foot', 'hand'], ordre: ['pres', 'res', 'rdv', 'auj'], masques: ['res', 'auj'] });
    await p.goto(BASE + '#suivis'); await attendre(p);
    const lu = await lirePrefs(p);
    ok(lu.suivis.join() === PREFS.suivis.join() && await p.locator('.resume-favori').count() === PREFS.suivis.length && p.erreurs.length === 0, 'anciens réglages : tous les favoris gardés, sans erreur');
    ok(!['villes', 'rayon', 'ordre', 'sports'].some((x) => x in lu), 'ville, rayon et anciens sports effacés du téléphone à l’ouverture');
    await p.context().close();
  }
  {
    // Sans favori : tout est montré, jamais une page vide (demande du propriétaire, 24/12)
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: [] });
    for (const e of ['#agenda', '#resultats']) {
      await p.goto(BASE + e); await attendre(p);
      ok(await p.locator('.ligne').count() > 0 && await p.getByRole('link', { name: 'Choisissez vos favoris' }).count() === 1 && await p.getByRole('button', { name: 'Mes favoris', exact: true }).count() === 0,
        `${e} sans favori : tous les matchs (${await p.locator('.ligne').count()} lignes) et une invitation, sans boutons inutiles`);
    }
    await p.getByRole('link', { name: 'Choisissez vos favoris' }).click(); await attendre(p);
    ok(await p.locator('h1').first().textContent() === 'Mes favoris' && await p.getByRole('heading', { name: 'Quelles équipes aimez-vous ?' }).count() === 1, 'l’invitation mène à « Mes favoris », avec une explication');
    // Retirer son dernier favori alors que « Mes favoris » est choisi : on retombe sur tout
    await p.goto(BASE + '#agenda'); await attendre(p);
    const c = p.locator('main .coeur').first(); await c.click(); await attendre(p);
    ok(await p.locator('.ligne').count() > 5 && await p.locator('.puce-sport.actif').count() === 1, 'premier cœur touché : la liste ne bouge pas');
    ok(await p.getByRole('button', { name: 'Mes favoris', exact: true }).count() === 1, 'premier favori : le bouton « Mes favoris » apparaît');
    await p.goto(BASE + '#suivis'); await attendre(p); await p.goto(BASE + '#agenda'); await attendre(p);
    ok(await p.getByRole('button', { name: 'Mes favoris', exact: true }).getAttribute('aria-pressed') === 'true', 'au retour, mes favoris d’abord');
    await p.locator('main .coeur.actif').first().click(); await attendre(p);
    ok(await p.locator('.ligne').count() > 0 && await p.getByRole('link', { name: 'Choisissez vos favoris' }).count() === 1, 'dernier favori retiré : tout s’affiche de nouveau');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('5 ter bis. Rangée unique et bouton « + » (étape 24)');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    await p.goto(BASE + '#agenda'); await attendre(p);
    const plus = p.getByRole('button', { name: 'Voir autre chose', exact: true });
    const dansEcran = () => plus.evaluate((b) => { const x = b.getBoundingClientRect(); return x.left >= 0 && x.right <= innerWidth && x.width >= 44 && x.height >= 44; });
    ok(await dansEcran(), '« + » visible en haut, assez grand pour le doigt');
    ok(await p.evaluate(() => { const [a, b] = document.querySelectorAll('.entete-boutons button'); const x = a.getBoundingClientRect(), y = b.getBoundingClientRect(); return a.classList.contains('bouton-autre') && Math.abs(x.top - y.top) < 1 && y.left - x.right > 0 && y.left - x.right < 16; }), '« + » juste à côté du choix sombre / clair');
    await p.locator('.rangee .puces').evaluate((x) => { x.scrollLeft = 9999; }); await p.waitForTimeout(100);
    ok(await dansEcran(), '« + » reste en place quand on fait défiler les favoris');
    await voir(p, 'Football');
    const sport = p.locator('.puce-sport');
    const lignes = await p.locator('.ligne .case-sport').evaluateAll((l) => l.map((x) => x.title));
    ok(await sport.textContent() === 'Football' && await sport.getAttribute('aria-pressed') === 'true' && lignes.length > 0 && lignes.every((t) => t === 'Football'), `Football choisi : son bouton en premier, seulement du football (${lignes.length})`);
    ok(await p.evaluate(() => document.activeElement.dataset.favori === 'sport'), 'la sélection du clavier suit le choix');
    ok(await p.locator('.rangee .actif').count() === 1 && await sport.evaluate((b) => b.getBoundingClientRect().left >= 0), 'un seul bouton en couleur, visible à l’écran');
    await filtrer(p, 'Femmes');
    ok(await p.locator('.filtres-actifs').getByText('Femmes').count() === 1, 'Hommes / Femmes : disponible dans « Filtrer » pour ce sport');
    await p.locator('a.onglet', { hasText: 'Résultats' }).click(); await attendre(p);
    ok(await sport.textContent() === 'Football' && await p.locator('.filtres-actifs').getByText('Femmes').count() === 1, 'le choix suit dans les Résultats');
    await sport.click(); await attendre(p);
    ok(await sport.count() === 0 && await p.locator('.puce-favoris').getAttribute('aria-pressed') === 'true' && await p.locator('.filtres-actifs').count() === 0, 'la croix ramène à mes favoris, sans filtre oublié');
    await voir(p, 'Formule 1'); await p.goto(BASE + '#agenda'); await attendre(p);
    await filtrer(p, 'À l’étranger');
    ok(await p.locator('.filtres-actifs').getByText('À l’étranger').count() === 1, 'En France / À l’étranger : disponible pour une épreuve');
    await p.locator('.rangee [data-favori="hockey:rapaces-de-gap"]').click(); await attendre(p);
    ok(await sport.count() === 0 && (await p.locator('.ligne').allTextContents()).every((t) => t.includes('Rapaces de Gap')), 'd’un sport à un favori en un seul geste');
    ok(await p.evaluate(async () => { const m = await import(new URL('js/modele.js', document.baseURI)); return !m.ETAT.parSport.has('motocross'); }), 'un sport jamais regardé n’est pas téléchargé');
    await plus.click();
    ok(await p.locator('.autre-chose .grille-choix').first().locator('button').count() === 15 && await p.getByRole('button', { name: 'Autre sport' }).count() === 0, '« + » : les 15 sports, sans réglage à faire');
    await p.locator('.autre-chose').getByRole('button', { name: 'Motocross', exact: true }).click(); await attendre(p);
    ok(await sport.textContent() === 'Motocross' && await p.locator('.ligne').count() > 0, 'un sport jamais regardé : ses dates arrivent');
    await plus.click(); await p.getByRole('link', { name: 'Ajouter un favori' }).click(); await attendre(p);
    ok(await p.locator('h1').first().textContent() === 'Mes favoris' && await p.locator('#feuille').isHidden(), '« Ajouter un favori » mène à « Mes favoris »');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
    // Sans favori : choisir un sport, puis revenir à tous les sports ; un favori ajouté passe ensuite en premier
    const v = await page(nav, { ...devices['iPhone SE'], viewport: { width: 320, height: 568 } }, { ...PREFS, suivis: [] });
    await v.goto(BASE + '#agenda'); await attendre(v);
    ok(await v.locator('.puce-sport').textContent() === 'Tous les sports', 'sans favori : la rangée dit « Tous les sports »');
    await voir(v, 'Football'); await v.locator('.puce-sport').click(); await attendre(v);
    ok(await v.locator('.puce-sport').textContent() === 'Tous les sports', 'sans favori : la croix ramène à tous les sports');
    ok(await v.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'téléphone étroit (320 px) : aucun débordement');
    await v.context().close();
  }

  console.log('5 ter bis. Appli rouverte un an après (étape 35)');
  {
    const UN_AN = new Date('2027-12-24T12:00:00Z');
    for (const [genere, attendu] of [[null, 1], ['2027-12-24T09:00:00Z', 0]]) {  // robot arrêté depuis un an, puis robot en marche
      SERVEUR.genere = genere;
      const p = await page(nav, devices['iPhone 13'], { ...PREFS, programme: [{ id: 'hockey:x9', sport: 'hockey', date: '2026-12-26T19:00:00Z', fin: '2026-12-26T19:00:00Z', nom: 'Vieux match' }] });
      await p.clock.setFixedTime(UN_AN);
      for (const onglet of ['agenda', 'programme', 'resultats', 'suivis', 'competition-magnus', 'equipe-hockey:rapaces-de-gap']) {
        await p.goto(BASE + '#' + onglet); await attendre(p);
        ok(await p.locator('.perime').count() === attendu && (await p.locator('#contenu').textContent()).length > 80, `un an après, ${genere ? 'données fraîches : pas d’avertissement' : 'données vieilles : c’est écrit'} (${onglet})`);
      }
      if (!genere) ok(/2026/.test(await p.locator('.perime').textContent()), 'l’avertissement donne la date, avec l’année');
      const prefs = await lirePrefs(p);
      ok(prefs.suivis.length === PREFS.suivis.length && prefs.programme.length === 0, 'un an après : les favoris sont gardés, le vieux programme est vidé');
      ok(p.erreurs.length === 0, 'un an après : aucune erreur ' + p.erreurs.join(' | '));
      await p.context().close();
    }
    SERVEUR.genere = null;
  }

  console.log('5 quater. Mon programme et mon calendrier (étapes 19 et 31)');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    const enregistre = () => p.evaluate((c) => JSON.parse(localStorage.getItem(c)), CLE);
    const message = () => p.locator('#message-texte').textContent();
    await p.goto(BASE + '#programme'); await attendre(p);
    ok(await p.locator('h1').first().textContent() === 'Programme' && await p.getByText('Votre programme est vide').count() === 1, 'programme vide : une phrase explique quoi faire');
    await p.getByRole('link', { name: 'Choisir dans l’Agenda' }).click(); await attendre(p);
    ok(p.url().endsWith('#agenda'), 'et un bouton mène à l’Agenda');
    const v = p.locator('.bouton-voir');
    const gap = p.locator('.ligne').filter({ hasText: 'Rapaces de Gap' });
    ok(await v.count() > 3 && await p.locator('.lien-agenda').count() === 0 && await v.evaluateAll((l) => l.every((b) => b.getBoundingClientRect().height >= 44 && b.textContent === 'Ajouter à mon programme' && b.getAttribute('aria-label').startsWith(b.textContent))), `Agenda : un seul bouton « Ajouter à mon programme » par ligne, assez grand pour le doigt (${await v.count()})`);
    ok(await gap.filter({ hasText: /reporté/i }).count() > 0 && await gap.filter({ hasText: /reporté/i }).locator('.bouton-voir').count() === 0, 'match reporté : pas de bouton d’ajout');
    await v.nth(2).focus(); await p.keyboard.press('Enter'); await attendre(p);
    ok(await p.evaluate(() => document.activeElement.textContent) === 'Dans mon programme' && await message() === 'Ajouté à mon programme', '« Ajouter à mon programme » : devient « Dans mon programme », annoncé, et la sélection au clavier reste dessus');
    await p.getByRole('button', { name: 'Annuler' }).click(); await attendre(p);
    ok((await enregistre()).programme.length === 0, '« Annuler » le retire');
    const autres = p.locator('.ligne').filter({ hasNotText: 'Rapaces de Gap' }).locator('.bouton-voir');
    await autres.nth(2).click(); await autres.nth(0).click(); await gap.locator('.bouton-voir').first().click(); await attendre(p);
    const choisis = (await enregistre()).programme;
    ok(choisis.length === 3 && choisis.every((x) => Object.keys(x).sort().join() === 'date,fin,id,nom,sport'), 'le téléphone garde seulement l’identifiant, le sport, les dates et le nom');
    await voir(p, 'Natation'); // un sport hors de mes favoris
    await v.first().click(); await attendre(p);
    await p.locator('a.onglet', { hasText: 'Programme' }).click(); await attendre(p);
    const attendu = (await enregistre()).programme.map((x) => x.date).sort();
    ok(await p.locator('.ligne').count() === 4 && attendu.length === 4, 'Programme : seulement les 4 choisis, même hors de mes favoris');
    const ordre = await p.evaluate(async () => { const m = await import(new URL('js/modele.js', document.baseURI)); const parId = new Map(m.tousLesEvenements().map((e) => [e.id.replace(/[^a-z0-9_-]/g, '_'), e.debut])); return [...document.querySelectorAll('.lien-agenda')].map((a) => parId.get(decodeURIComponent(a.href.split('/').pop().replace('.ics', '')))); });
    ok(ordre.join() === attendu.join(), 'dans l’ordre des dates');
    ok(await p.locator('.bouton-voir').count() === 0 && await p.locator('.tv-courte').count() > 0, 'avec les chaînes TV');
    await p.reload(); await attendre(p); await attendre(p);
    ok(await p.locator('.ligne').count() === 4, 'tout est encore là après fermeture');
    const liens = await p.locator('.lien-agenda').evaluateAll((as) => as.map((a) => [a.href, a.target, a.rel]));
    ok(liens.length === 4 && liens.every(([u, t, r]) => u.startsWith(BASE + 'data/agenda/') && t === '_blank' && r.includes('noopener')), '« Mon calendrier » sur chaque ligne, sur ce site');
    const reponses = await Promise.all(liens.map(([u]) => p.request.get(u)));
    const textes = await Promise.all(reponses.map((x) => x.text()));
    ok(reponses.every((x) => x.status() === 200) && textes.every((t) => t.startsWith('BEGIN:VCALENDAR\r\n') && t.endsWith('END:VCALENDAR\r\n')), 'chaque lien mène à un vrai fichier de calendrier');
    const ligne = gap.first();
    const fichier = await (await p.request.get(await ligne.locator('.lien-agenda').evaluate((a) => a.href))).text();
    const heureAffichee = await ligne.locator('.case-txt').textContent();
    const debut = fichier.match(/DTSTART:(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)00Z/);
    const heureFichier = debut && new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', hour: '2-digit', minute: '2-digit' }).format(new Date(Date.UTC(debut[1], debut[2] - 1, debut[3], debut[4], debut[5])));
    ok(heureFichier === heureAffichee, `le calendrier a la même heure que l’appli (${heureAffichee})`);
    ok(await p.evaluate(() => [...document.querySelectorAll('.bouton-ligne')].every((a) => a.getBoundingClientRect().height >= 44) && document.documentElement.scrollWidth <= innerWidth), 'boutons assez grands pour le doigt, sans débordement');
    await ligne.getByRole('button', { name: /^Retirer de mon programme/ }).click(); await attendre(p);
    ok(await p.locator('.ligne').count() === 3 && await message() === 'Retiré de mon programme', '« Retirer » enlève la ligne');
    await p.getByRole('button', { name: 'Annuler' }).click(); await attendre(p);
    ok(await p.locator('.ligne').count() === 4, '« Annuler » la remet');
    await p.goto(BASE + '#agenda'); await attendre(p); await p.locator('.puce-favoris').click(); await attendre(p);
    ok(await p.locator('.bouton-voir.actif').count() === 3, 'Agenda : les choisis restent cochés');
    await p.goto(BASE + '#resultats'); await attendre(p);
    ok(await p.locator('.bouton-voir').count() === 0, 'Résultats : pas de bouton d’ajout sur un match passé');
    await p.goto(BASE + '#epreuve-f1:2027-7'); await attendre(p);
    await p.getByRole('button', { name: /^Ajouter à mon programme : / }).click(); await attendre(p);
    ok(await p.locator('.bouton-voir-large.actif').count() === 1 && (await enregistre()).programme.length === 5, 'fiche d’un Grand Prix : bouton « Ajouter à mon programme »');
    await p.goto(BASE + '#equipe-hockey:rapaces-de-gap'); await attendre(p);
    ok(await p.locator('.compacte .bouton-voir').count() > 0 && await p.locator('.compacte .bouton-voir.actif').count() === 1 && await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'fiche équipe : « Ajouter à mon programme » par match à venir, sans débordement');
    p.on('dialog', (d) => { ok(/programme/.test(d.message()), '« Effacer mes choix » prévient aussi pour le programme'); d.accept(); });
    await p.goto(BASE + '#suivis'); await attendre(p);
    await p.getByRole('button', { name: 'Effacer mes choix' }).click(); await attendre(p); await attendre(p);
    ok(!(((await enregistre()) || {}).programme || []).length, 'et il est bien effacé');
    ok(p.requetes.every((u) => u.startsWith(BASE)), 'rien n’est envoyé ailleurs');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  {
    // Événements passés, déplacés, renommés ou disparus, et valeurs piégées
    const lire = (f) => JSON.parse(fs.readFileSync(path.join(RACINE, 'data', 'sports', f + '.json'), 'utf8')).evenements;
    const t = DATE_DU_TEST;
    const hockey = lire('hockey'); const f1 = lire('f1');
    const fini = hockey.filter((e) => e.statut === 'termine' && e.debut < t).at(-1);
    const futur = hockey.filter((e) => e.statut === 'a_venir' && e.debut > t)[1];
    const gp = f1.filter((e) => e.statut === 'a_venir' && e.debut > t && e.ville && !e.nom.includes(e.ville))[0];
    const jours = (n) => new Date(Date.parse(DATE_DU_TEST) + n * 864e5).toISOString().slice(0, 19) + 'Z';
    const c = (id, sport, date, nom, fin = date) => ({ id, sport, date, fin, nom });
    const programme = [
      c(fini.id, 'hockey', fini.debut, 'Match fini'),
      c(futur.id, 'hockey', jours(-20), 'Match déplacé'),
      c('f1:ancien-id', 'f1', gp.debut, `${gp.nom}, ${gp.ville}`, gp.fin || gp.debut),
      c('hockey:disparu', 'hockey', jours(5), 'Match disparu'),
      c('hockey:disparu-passe', 'hockey', jours(-3), 'Match disparu et passé'),
      c('hockey:trop-vieux', 'hockey', jours(-9), 'Match trop vieux'),
      c('hockey:x1', 'curling', jours(5), 'Sport inconnu'), c('../../etc', 'hockey', jours(5), 'Chemin piégé'), c('hockey:x2', 'hockey', 'demain', 'Date fausse'),
      c('hockey:x3', 'hockey', jours(5), '<img src=x onerror=alert(1)>'), c('hockey:x4', 'hockey', jours(5), 'n'.repeat(121)), c('hockey:x5', 'hockey', jours(5), 'Fin avant le début', jours(1)),
      { ...c('hockey:disparu', 'hockey', jours(5), 'En double') }, null, 7, 'texte', { id: { a: 1 } },
    ];
    const p = await page(nav, devices['iPhone SE'], { ...PREFS, suivis: [], programme });
    await p.goto(BASE + '#programme'); await attendre(p); await attendre(p);
    const aVenir = p.locator('.contenu > div > .lignes .ligne, main > div > .lignes .ligne'); const passes = p.getByRole('region', { name: 'Déjà passés' }).locator('.ligne');
    const garde = await p.evaluate((k) => JSON.parse(localStorage.getItem(k)).programme, CLE);
    ok(garde.map((x) => x.id).join() === [fini.id, futur.id, gp.id, 'hockey:disparu', 'hockey:disparu-passe'].join(), 'valeurs piégées, doublons et événements de plus d’une semaine : écartés' + ` (${garde.map((x) => x.id).join()})`);
    ok(garde[1].date === futur.debut && await aVenir.filter({ hasText: futur.domicile }).count() === 1, 'match déplacé : la nouvelle date s’affiche toute seule');
    ok(await aVenir.filter({ hasText: gp.nom }).count() === 1, 'identifiant changé par la source : la course est retrouvée par son nom et sa date');
    ok(await aVenir.filter({ hasText: 'Match disparu' }).filter({ hasText: 'Plus publié par la source' }).count() === 1 && await passes.filter({ hasText: 'Match disparu et passé' }).count() === 1, 'événement plus publié : jamais effacé en silence');
    ok(await passes.filter({ hasText: fini.domicile }).locator('.score-case').count() === 2, 'match fini : son score, sous « Déjà passés »');
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.onglet span')].every((x) => x.scrollWidth <= x.clientWidth + 1 && x.getClientRects().length === 1) && document.querySelector('.entete .titre-1').scrollWidth <= document.querySelector('.entete .titre-1').clientWidth), 'petit téléphone (320 px) : les 4 onglets et le titre tiennent');
    ok(await p.locator('.boutons-ligne').evaluateAll((l) => l.every((x) => new Set([...x.children].map((b) => b.getBoundingClientRect().top)).size === 1)), '« Mon calendrier » et « Retirer » côte à côte');
    ok(await p.locator('main img').count() === 0 && p.erreurs.length === 0, 'aucun code injecté, sans erreur' + p.erreurs.join(' | '));
    await p.context().close();
    const q = await page(nav, devices['Pixel 7'], { ...PREFS, programme: Array.from({ length: 130 }, (_, i) => c('hockey:n' + i, 'hockey', jours(30), 'Match ' + i)) });
    await q.goto(BASE + '#agenda'); await attendre(q);
    await q.locator('.bouton-voir').first().click(); await attendre(q);
    ok(await q.locator('#message-texte').textContent() === '100 événements au plus : retirez-en un d’abord.' && await q.locator('.bouton-voir.actif').count() === 0, '100 événements au plus');
    await q.context().close();
    // Course publiée ensuite par catégorie : « Manche 5 – Koksijde » → « … · Élite hommes »
    const r = await page(nav, { ...devices['Pixel 7'], serviceWorkers: 'block' }, { ...PREFS, programme: [c('uci:c1', 'biathlon', jours(-2).slice(0, 10) + 'T00:00:00Z', 'Manche 5 – Koksijde')] });
    await r.route('**/data/sports/biathlon.json', async (route) => {
      const d = JSON.parse(fs.readFileSync(path.join(RACINE, 'data', 'sports', 'biathlon.json'), 'utf8'));
      const modele = d.evenements.find((e) => e.statut === 'termine' && e.resultat);
      const faux = (id, nom, n) => ({ ...modele, id, nom, ville: 'Koksijde', debut: jours(n).slice(0, 10) + 'T00:00:00Z', fin: null });
      d.evenements.push(faux('uci:r1', 'Manche 5 – Koksijde · Élite hommes', -2), faux('uci:r2', 'Manche 5 – Koksijde · Élite femmes', -2), faux('uci:r3', 'Manche 5 – Koksijde · Élite femmes', -30), faux('uci:r4', 'Manche 6 – Gavere · Élite femmes', -2));
      await route.fulfill({ json: d });
    });
    await r.goto(BASE + '#programme'); await attendre(r); await attendre(r);
    ok(await r.locator('.ligne').filter({ hasText: 'Koksijde' }).count() === 2 && await r.locator('.ligne').count() === 2, 'course publiée ensuite par catégorie : le choix retrouve ses 2 résultats, et rien d’autre');
    await r.context().close();
  }

  {
    const c = await nav.newContext(devices['iPhone 13']);
    await c.clock.setFixedTime(new Date(DATE_DU_TEST));
    await c.addInitScript(([cle, prefs]) => {
      if (!localStorage.getItem(cle)) localStorage.setItem(cle, JSON.stringify(prefs));
      Object.defineProperty(navigator, 'standalone', { value: true });
      navigator.canShare = () => true;
      navigator.share = async (x) => { window.partage = [x.files.length, x.files[0].name, x.files[0].type, await x.files[0].text()]; };
    }, [CLE, PREFS]);
    const p = await c.newPage(); const erreurs = []; p.on('pageerror', (e) => erreurs.push(e.message)); p.on('console', (m) => { if (m.type() === 'error') erreurs.push(m.text()); });
    await p.goto(BASE + '#agenda'); await attendre(p);
    await p.locator('.bouton-voir').first().click(); await attendre(p);
    await p.goto(BASE + '#programme'); await attendre(p);
    const fichier = await p.locator('.lien-agenda').first().evaluate((a) => a.href);
    await p.locator('.lien-agenda').first().click(); await attendre(p);
    const feuille = p.getByRole('dialog', { name: 'Mettre dans mon calendrier' });
    const versSafari = await feuille.getByRole('link', { name: 'Ouvrir le calendrier' }).getAttribute('href');
    ok(c.pages().length === 1 && p.url() === BASE + '#programme' && versSafari === fichier.replace(/^http:/, 'x-safari-https:'), 'iPhone, appli installée : pas de page blanche, le même fichier s’ouvre dans Safari');
    await feuille.getByRole('button', { name: /^Autre façon/ }).click(); await attendre(p);
    const partage = await p.evaluate(() => window.partage);
    ok(partage && partage[0] === 1 && partage[1] === 'evenement.ics' && partage[2] === 'text/calendar' && partage[3].startsWith('BEGIN:VCALENDAR'), 'iPhone : ou le fichier de calendrier est confié à la fenêtre de partage');
    ok(erreurs.length === 0, 'sans erreur' + (erreurs.length ? ' : ' + erreurs.join(' | ') : ''));
    await c.close();
  }

  console.log('5 quinquies. Suivre une équipe dans son calendrier (étape 23)');
  {
    const ouvrir = async (options, id) => {
      const p = await page(nav, options, PREFS);
      await p.goto(BASE + '#equipe-' + id); await attendre(p);
      const bouton = p.getByRole('button', { name: 'Suivre dans mon calendrier' });
      if (await bouton.count()) { await bouton.focus(); await p.keyboard.press('Enter'); await attendre(p); }
      return [p, p.getByRole('dialog', { name: 'Suivre dans mon calendrier' })];
    };
    const [p, feuille] = await ouvrir(devices['iPhone 13'], 'hockey:rapaces-de-gap');
    const adresse = BASE + 'data/agenda/equipes/hockey_rapaces-de-gap.ics';
    ok(await feuille.getByRole('link', { name: 'S’abonner' }).getAttribute('href') === adresse.replace(/^http:/, 'webcal:') && (await feuille.textContent()).includes('Rapaces de Gap'), 'iPhone : « S’abonner » ouvre le calendrier de l’équipe (webcal, ce site), aussi au clavier');
    ok(await feuille.locator('a, button').evaluateAll((l) => l.every((x) => x.getBoundingClientRect().height >= 44)) && await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'boutons assez grands, aucun débordement');
    const fichier = await (await p.request.get(adresse)).text();
    const debuts = [...fichier.matchAll(/DTSTART(?:;VALUE=DATE)?:(\d{8})/g)].length;
    await p.getByRole('button', { name: 'Fermer' }).click(); await attendre(p);
    const fiche = await p.locator('.compacte').evaluateAll((l) => l.map((x) => x.querySelector('.compacte-titre').textContent));
    const titres = [...fichier.replace(/\r\n /g, '').matchAll(/^SUMMARY:(.*)\r$/gm)].map((m) => m[1].replace(/\\/g, ''));
    ok(fiche.length > 0 && fiche.every((t) => titres.some((x) => x.includes(t))) && titres.every((t) => t.includes('Rapaces de Gap')) && debuts === titres.length, `le calendrier a tous les matchs de la fiche et seulement ceux de l’équipe (${titres.length})`);
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
    for (const [nom, options] of [['Android', devices['Pixel 7']], ['ordinateur', { viewport: { width: 1280, height: 800 }, userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130' }]]) {
      const [a, f] = await ouvrir({ ...options, permissions: ['clipboard-read', 'clipboard-write'] }, 'hockey:rapaces-de-gap');
      await f.getByRole('button', { name: /Copier l’adresse/ }).click(); await attendre(a);
      const google = f.getByRole('link', { name: /Google Agenda/ });
      ok(await a.evaluate(() => navigator.clipboard.readText()) === adresse && await f.getByRole('link', { name: 'S’abonner' }).count() === 0
        && (nom === 'Android' ? (await f.textContent()).includes('depuis un ordinateur') : (await google.getAttribute('href')).startsWith('https://calendar.google.com/') && (await google.getAttribute('rel')).includes('noopener')), `${nom} : l’adresse est copiée, avec la marche à suivre`);
      ok(a.erreurs.length === 0, 'sans erreur' + (a.erreurs.length ? ' : ' + a.erreurs.join(' | ') : ''));
      await a.context().close();
    }
    const q = await page(nav, devices['iPhone 13'], PREFS);
    const nb = async (hash) => { await q.goto(BASE + hash); await attendre(q); return [await q.getByRole('button', { name: 'Suivre dans mon calendrier' }).count(), await q.locator('.compacte .bouton-voir').count()]; };
    const [edf] = await nb('#equipe-edf-foot-h');
    const [ski] = await nb('#equipe-edf-biathlon-f');
    ok(edf === 1 && ski === 0, 'équipe de France de foot : bouton présent ; sport individuel : pas de bouton');
    const sansMatch = await q.evaluate(async () => {
      const m = await import('./js/modele.js');
      const avenir = m.tousLesEvenements().filter(m.estAVenir);
      return (m.ETAT.index.equipes.find((x) => m.ETAT.parSport.has(x.sport) && !avenir.some((e) => m.concerne(x.id, e))) || {}).id;
    });
    ok(sansMatch && (await nb('#equipe-' + sansMatch))[0] === 0, `équipe sans match à venir : pas de bouton (${sansMatch})`);
    await q.context().close();
  }

  console.log('6. Plus de ville : ni position, ni réglage ; les clubs se trouvent par la recherche');
  {
    const p = await page(nav, { ...devices['iPhone 13'], geolocation: { latitude: 44.56, longitude: 6.08 }, permissions: ['geolocation'] }, PREFS);
    await p.addInitScript(() => { const g = navigator.geolocation.constructor.prototype; for (const f of ['getCurrentPosition', 'watchPosition']) g[f] = () => { sessionStorage.setItem('position', '1'); }; });
    for (const e of ['#agenda', '#resultats', '#suivis', '#bienvenue']) { await p.goto(BASE + e); await attendre(p); }
    ok(await p.evaluate(() => sessionStorage.getItem('position')) === null, 'position autorisée par le navigateur : l’appli ne la demande quand même pas');
    ok(!p.requetes.some((u) => /villes\.json/.test(u)), 'la liste des villes n’est plus téléchargée');
    await p.goto(BASE + '#suivis'); await attendre(p);
    ok(await p.getByText(/Mes villes|près de chez moi|Me localiser|Rayon/i).count() === 0, 'Mes favoris : plus aucun réglage de ville');
    const chercher = async (texte) => { await p.locator('.champ').fill(texte); await p.waitForTimeout(150); return p.locator('.lignes-favoris li:visible'); };
    let choix = await chercher('gap');
    const noms = await choix.locator('.choix-nom').allTextContents();
    ok(['Gap Handball', 'Gap Foot 05', 'Gap Hautes-Alpes Rugby'].every((n) => noms.includes(n)) && await choix.filter({ hasText: 'Rapaces de Gap' }).locator('[aria-checked="true"]').count() === 1, `chercher « gap » : les clubs de la ville, cœur déjà plein pour un favori (${noms.join(', ')})`);
    const foot = choix.filter({ hasText: 'Gap Foot 05' });
    const actus = await foot.locator('a').evaluateAll((as) => as.map((a) => [a.href, a.target, a.rel]));
    ok(actus.length === 1 && actus[0][0].startsWith('https://') && actus[0][1] === '_blank' && actus[0][2] === 'noopener noreferrer' && await foot.getByText(/calendrier pas disponible/).count() === 1, 'club sans calendrier : dit clairement, avec un lien « Actus »');
    await choix.filter({ hasText: 'Gap Handball' }).first().locator('button').click(); await attendre(p);
    ok((await lirePrefs(p)).suivis.includes('hand:gap-handball') && await choix.filter({ hasText: 'Gap Handball' }).first().locator('[aria-checked="true"]').count() === 1, 'toucher un club : son cœur se remplit, la recherche reste ouverte');
    await p.getByRole('button', { name: 'Effacer la recherche' }).click(); await attendre(p);
    ok(await p.locator('.champ').inputValue() === '' && await p.locator('.resume-favori').filter({ hasText: 'Gap Handball' }).count() === 1, 'recherche effacée : le club a sa carte');
    choix = await chercher('embrun');
    ok(await choix.count() > 0, 'chercher « embrun » : son club');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 ter. Clubs locaux : liens vers leurs pages');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    await p.goto(BASE + '#equipe-hand%3Agap-handball'); await attendre(p);
    ok(await p.getByText('Draguignan Var Handball').count() > 0, 'fiche Gap Handball : le match contre Draguignan est à venir');
    const club = p.locator('section.bloc-club');
    ok(await club.getByRole('heading', { name: 'Voir les actus du club' }).count() === 1, 'fiche équipe : bloc « Voir les actus du club »');
    const liens = await club.locator('a').evaluateAll((as) => as.map((a) => [a.href, a.target, a.rel]));
    ok(liens.length === 4 && liens.every(([u, t, r]) => u.startsWith('https://') && t === '_blank' && r === 'noopener noreferrer'),
      'liens du club : 4 liens https, nouvel onglet, sans transmettre la page d’origine');
    ok(!p.requetes.some((u) => /facebook|instagram|youtube/.test(u)), 'aucune page de réseau social chargée par l’appli');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 quater. Accès et saisies : rien de personnel ne quitte le téléphone, adresses et saisies piégées sans effet');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    const requetes = [];
    p.on('request', (r) => requetes.push({ url: r.url(), methode: r.method() }));
    const plantages = [];
    p.on('pageerror', (e) => plantages.push(String(e)));
    for (const ecran of ['#accueil', '#agenda', '#resultats', '#equipe-hand%3Agap-handball', '#competition-f1', '#suivis']) {
      await p.goto(BASE + ecran); await attendre(p);
    }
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

  console.log('6 quinquies. Athlètes des listes officielles et résultats de mes favoris');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    const requetes = [];
    p.on('request', (r) => requetes.push(r.url()));
    await p.goto(BASE + '#resultats'); await attendre(p);
    ok(!requetes.some((u) => u.includes('/data/athletes/cyclisme_route.json')), 'la liste des cyclistes n’est pas chargée tant qu’on ne la demande pas');
    ok(await p.getByRole('button', { name: 'Mes favoris', exact: true }).getAttribute('aria-pressed') === 'true', 'Résultats : s’ouvre sur mes favoris quand j’en ai');
    ok(await p.locator('.ligne').count() > 0 && await p.locator('.ligne').filter({ hasText: 'Rapaces de Gap' }).locator('.score-case').count() > 0, 'Résultats « Mes favoris » : une liste, avec les scores');
    ok(await p.locator('.pour').filter({ hasText: /^Camille Roussel : \d+(er|e)$/ }).count() > 0, 'Résultats : la place de l’athlète favorite est écrite au-dessus de la course');
    await afficher(p, 'Tous les sports');
    const comps = p.locator('.bloc-competition');
    ok(await comps.count() > 0 && await comps.first().locator('.lien-suite').count() === 1 && await comps.first().locator('.tete-competition .coeur').count() === 1,
      `Résultats « Tous les sports » : la dernière journée de chaque compétition (${await comps.count()}), avec un cœur et un lien pour tout voir`);
    ok(await p.locator('.bloc-competition .ligne').count() <= (await comps.count()) * 3, 'Résultats « Tous les sports » : 3 lignes au plus par compétition (page courte)');
    await p.goto(BASE + '#suivis'); await attendre(p);
    const cartes = p.locator('.resume-favori');
    ok(await cartes.count() === PREFS.suivis.length, `Mes favoris : une carte par favori (${await cartes.count()} sur ${PREFS.suivis.length})`);
    ok(await cartes.filter({ hasText: 'Camille Roussel' }).locator('.tuile').count() > 0, 'Mes favoris : la forme de l’athlète favorite (places des dernières courses)');
    await cartes.filter({ hasText: 'Rapaces' }).locator('a').click(); await attendre(p);
    ok(decodeURIComponent(new URL(p.url()).hash) === '#equipe-hockey:rapaces-de-gap' && await p.locator('h1').textContent() === 'Rapaces de Gap', 'toucher une carte ouvre la fiche du favori');
    ok(await p.locator('.carte-classement tr.mien').filter({ hasText: 'Rapaces de Gap' }).count() === 1, 'fiche équipe : petit classement de sa compétition, l’équipe en couleur');
    for (const [lien, titre] of [['favori-hockey:rapaces-de-gap', 'Rapaces de Gap'], ['favori-biathlon:camille-roussel', 'Camille Roussel'], ['favori-tous', 'Mes favoris']]) {
      await p.goto(BASE + '#' + lien); await attendre(p);
      ok(await p.locator('h1').textContent() === titre, `ancien lien partagé #${lien} : mène à « ${titre} »`);
    }
    // Un suivi enregistré avant le 18/12 qui ne désigne qu'une équipe féminine est converti (« -f ») ; l'OM reste l'OM.
    const ancien = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: ['hand:metz-handball', 'foot:paris-saint-germain'] });
    await ancien.goto(BASE + '#suivis'); await attendre(ancien);
    const convertis = await ancien.evaluate((c) => JSON.parse(localStorage.getItem(c)).suivis, CLE);
    ok(convertis.join(',') === 'hand:metz-handball-f,foot:paris-saint-germain', `anciens suivis convertis une fois (${convertis.join(', ')})`);
    await ancien.context().close();
    // Équipes féminines : leur propre identifiant (« -f »), pour ne pas mélanger l'OM et l'OM féminin
    await p.goto(BASE + '#agenda'); await attendre(p); await afficher(p, 'Tous les sports');
    const fem = p.locator('a.equipe:has(abbr.mention-f)').first();
    ok(await fem.count() === 0 || (await fem.getAttribute('href')).endsWith('-f'), 'une équipe féminine a son propre lien (identifiant en « -f »)');

    // Suivre un athlète : la même recherche que pour une équipe
    await p.goto(BASE + '#suivis'); await attendre(p);
    const champ = p.locator('.champ');
    await champ.fill('fic'); await attendre(p);
    ok(requetes.some((u) => u.endsWith('/data/athletes/ski_alpin.json')), 'les listes d’athlètes sont chargées à la première recherche');
    const trouves = p.locator('.lignes-favoris li:visible');
    const noms = await trouves.locator('.choix-nom').allTextContents();
    ok(noms.includes('Alexis Fictif') && noms.includes('Camille Fictive') && !noms.includes('Jonas Exemple'), 'recherche « fic » : les athlètes de ce nom, tous sports');
    ok(!noms.some((n) => /<|script/i.test(n)), 'aucun nom piégé dans la liste');
    await champ.fill('fictif ski alpin'); await p.waitForTimeout(300);
    ok((await trouves.locator('.choix-nom').allTextContents()).join() === 'Alexis Fictif', 'nom et sport ensemble : un seul résultat');
    await trouves.getByRole('checkbox', { name: /Alexis Fictif/ }).click(); await attendre(p);
    const prefs = await p.evaluate((c) => JSON.parse(localStorage.getItem(c)), CLE);
    ok(prefs.suivis.includes('ski_alpin:alexis-fictif'), 'l’athlète choisi est suivi (enregistré sur le téléphone)');
    await p.goto(BASE + '#athlete-ski_alpin%3Aalexis-fictif'); await attendre(p);
    const sous = await p.locator('.fiche-sous').first().textContent();
    ok(await p.locator('h1').textContent() === 'Alexis Fictif' && /Senior · Niveau national · Slalom géant, Slalom/.test(sous), 'fiche athlète : catégorie, niveau et disciplines');
    const publie = fs.readFileSync(path.join(RACINE, 'data', 'athletes', 'ski_alpin.json'), 'utf8');
    ok(!/naissance|birth|club|1998|9000001/i.test(publie), 'fichier des athlètes publié : ni date de naissance, ni club, ni numéro de licence');
    await p.context().close();

    const vide = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: [] });
    await vide.goto(BASE + '#resultats'); await attendre(vide);
    ok(await vide.locator('.bloc-competition').count() > 0, 'sans favori : Résultats s’ouvre sur « Tous les sports », pas sur une page vide');
    await vide.context().close();
  }

  console.log('6 undecies. Classements : petit classement dans les Résultats, classement complet dans la fiche');
  {
    const suivis = ['hockey:rapaces-de-gap', 'hockey:dragons-de-rouen', 'rugby:section-paloise', 'hand:gap-handball', 'comp:f1', 'comp:motogp'];
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, suivis });
    const favori = async (id) => { await p.locator(`.rangee [data-favori="${id}"]`).click(); await attendre(p); };
    const cartes = p.locator('.carte-classement');
    const titres = async () => (await cartes.locator('h2').allTextContents()).join('|');
    await p.goto(BASE + '#resultats'); await attendre(p); await attendre(p);
    ok(await titres() === 'Ligue Magnus|Top 14|Champions Cup · Poule 2|Nationale 3 masculine|Championnat du monde de F1 · Pilotes', `Mes favoris : un petit classement par compétition (${await titres()})`);
    ok(await cartes.first().locator('tr.mien').count() === 2, 'deux favoris dans la même compétition : un seul classement, les deux en couleur');
    ok(await p.locator('.classements-courts').evaluate((x) => x.scrollWidth > x.clientWidth) && await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'la rangée glisse, la page ne déborde pas');
    await p.locator('.classements-courts').evaluate((x) => { x.scrollLeft = 300; }); await attendre(p);
    await p.locator('.ligne .coeur:not(.actif)').first().click(); await attendre(p);
    ok(await p.locator('.classements-courts').evaluate((x) => x.scrollLeft > 200), 'un cœur touché : la rangée de classements garde sa position');
    await favori('rugby:section-paloise');
    ok(await titres() === 'Top 14|Champions Cup · Poule 2' && await p.getByRole('heading', { name: 'Derniers résultats' }).count() === 1, 'une équipe dans deux compétitions : ses deux classements, puis ses résultats');
    await favori('hand:gap-handball');
    const lignes = await cartes.locator('tbody tr').evaluateAll((l) => l.map((x) => ({ rang: x.querySelector('.pos').textContent, mien: x.className === 'mien' })));
    ok(lignes.map((l) => l.rang).join() === '6,7,8,9,10' && lignes[2].mien, 'cinq lignes, mon équipe au milieu');
    await favori('comp:f1');
    ok(await cartes.count() === 1 && await cartes.locator('tbody tr .pos').first().textContent() === '1' && await cartes.locator('tr.mien').count() === 0, 'une compétition favorite : ses premiers');
    await favori('comp:motogp');
    ok(await cartes.count() === 0 && await p.getByText('Classement', { exact: false }).count() === 0, 'pas de classement publié : rien n’est affiché, ni cadre ni message');
    await favori('hockey:rapaces-de-gap');
    await p.getByRole('link', { name: 'Classement complet : Ligue Magnus' }).count().then(async (n) => { if (!n) await favori('hand:gap-handball'); });
    await p.locator('.carte-classement .lien-suite').first().click(); await attendre(p); await attendre(p);
    ok(await p.locator('.segment button[aria-pressed="true"], .segment .actif').first().textContent() === 'Classement' && await p.locator('section.classement tr.mien').count() >= 1
      && await p.locator('section.classement tbody tr').count() > 5, '« Classement complet » ouvre le classement entier, mon équipe en couleur');
    ok((await p.locator('section.classement thead th').allTextContents()).join('|') === 'Pos.|Équipe|J|Pts', 'colonnes : position, équipe, matchs joués, points');
    await p.goto(BASE + '#competition-motogp'); await attendre(p);
    ok((await p.locator('.segment-large button').allTextContents()).join('|') === 'Calendrier|Résultats' && await p.locator('.ligne').count() > 0, 'compétition sans classement : la rubrique n’est pas proposée, et la fiche n’est pas vide');
    const barre = await p.locator('#nav').boundingBox();
    ok(Math.abs(barre.y + barre.height - p.viewportSize().height) < 2, 'téléphone : les 4 onglets sont en bas de l’écran');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));

    // Première, dernière place, et données inattendues : contrôlées dans l'appli elle-même.
    const essais = await p.evaluate(async () => {
      const { fenetre } = await import('./js/vues/classements.js');
      const l = (n) => Array.from({ length: n }, (_, i) => i + 1);
      const f = (n, ...miens) => fenetre(l(n), (x) => miens.includes(x)).join();
      return [f(12, 1), f(12, 12), f(12, 6), f(4, 4), f(12), f(12, 3, 6), f(12, 2, 11), f(0)];
    });
    ok(JSON.stringify(essais) === JSON.stringify(['1,2,3,4,5', '8,9,10,11,12', '4,5,6,7,8', '1,2,3,4', '1,2,3,4,5', '2,3,4,5,6', '1,2,3,4,5', '']), 'première place, dernière place, petite poule : toujours cinq lignes au plus');
    const piege = await page(nav, { ...devices['iPhone 13'], serviceWorkers: 'block' }, { ...PREFS, suivis: ['hockey:rapaces-de-gap'] });
    const magnus = JSON.parse(fs.readFileSync(path.join(RACINE, 'data/competitions/magnus.json'), 'utf8'));
    magnus.collecte_le = '2026-12-10T08:00:00Z';
    magnus.tableaux[0].lignes = [{ rang: 1, nom: '<img src=x onerror=alert(1)>', points: 3 }, { rang: 'x', nom: 'Sans rang', points: 1 }, null, { rang: 2, nom: 'Rapaces de Gap', points: 2 }];
    await piege.route('**/data/competitions/magnus.json', (r) => r.fulfill({ json: magnus }));
    await piege.goto(BASE + '#competition-magnus'); await attendre(piege);
    await piege.getByRole('button', { name: 'Classement', exact: true }).click(); await attendre(piege);
    ok(await piege.locator('main img').count() === 0 && await piege.locator('section.classement tbody tr').count() === 2, 'classement piégé : écrit en texte, les lignes illisibles sont écartées');
    ok(await piege.getByText('la source ne répond plus depuis').count() === 1, 'classement repris d’une ancienne publication : sa date est écrite');
    magnus.collecte_le = '2026-12-19T08:00:00Z'; magnus.en_retard = true;
    await piege.reload(); await attendre(piege);
    await piege.getByRole('button', { name: 'Classement', exact: true }).click(); await attendre(piege);
    ok(await piege.getByText('Les tout derniers matchs n’y sont pas encore.').count() === 1, 'classement en retard d’une journée : c’est écrit');
    const sans = await page(nav, { ...devices['iPhone 13'], serviceWorkers: 'block' }, { ...PREFS, suivis: ['hockey:rapaces-de-gap'] });
    await sans.route('**/data/competitions/*.json', (r) => r.abort());
    await sans.goto(BASE + '#resultats'); await attendre(sans); await attendre(sans);
    ok(await sans.locator('.carte-classement').count() === 0 && await sans.locator('.ligne').count() > 0, 'classement impossible à charger : les résultats restent affichés, sans cadre vide');
    for (const x of [p, piege, sans]) await x.context().close();
  }

  console.log('6 sexies. Cyclocross (sources UCI) : courses à venir et classement des 30 premiers');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    await p.goto(BASE + '#epreuve-uci%3Ar700001'); await attendre(p);
    ok(await p.locator('h1').textContent() === 'Manche 1 – Villefictive · Élite hommes', 'fiche d’une manche de Coupe du monde de cyclocross');
    ok(await p.getByRole('heading', { name: 'Classement (30 premiers)' }).count() === 1
      && await p.locator('section.classement table').first().locator('tbody tr').count() === 30, 'classement : les 30 premiers');
    ok(await p.locator('section.classement tr.fr').first().textContent().then((t) => t.includes('Jules Fictif')), 'les Français sont mis en avant dans le classement');
    ok(await p.getByRole('heading', { name: 'Les autres Français' }).count() === 1
      && (await p.locator('section.classement table').nth(1).textContent()).includes('Léo Invente'),
      'les Français classés après la 30e place sont listés à part');
    await p.goto(BASE + '#competition-cyclocross_cdm'); await attendre(p);
    ok(await p.getByText('Manche 2 – Futureville').count() > 0, 'la prochaine manche (calendrier de l’UCI) apparaît dans la fiche compétition');
    const publie = fs.readFileSync(path.join(RACINE, 'data', 'sports', 'cyclocross.json'), 'utf8');
    ok(!/BirthDate|Age"|EQUIPE FICTIVE|PIRATE|Bib/i.test(publie), 'fichier publié : ni date de naissance, ni âge, ni équipe, ni course piégée');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 septies. Hockey (site de la FFHG) et Mondial de hand (site de l’IHF)');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    await p.goto(BASE + '#competition-magnus'); await attendre(p);
    await p.getByText('Classement', { exact: true }).first().click(); await attendre(p);
    const ligneGap = p.locator('section.classement tr').filter({ hasText: 'Rapaces de Gap' });
    ok(await ligneGap.count() === 1 && (await ligneGap.textContent()).includes('41') && (await ligneGap.textContent()).includes('14 V · 9 D'),
      'Ligue Magnus : classement publié par la fédération (points, victoires, défaites)');
    await p.goto(BASE + '#equipe-hockey%3Arapaces-de-gap'); await attendre(p);
    ok(await p.getByText('Pionniers de Chamonix Mont-Blanc').count() > 0, 'fiche des Rapaces : matchs venus de la fédération, noms habituels gardés');
    await p.goto(BASE + '#competition-mondial_hand'); await attendre(p);
    await p.locator('.segment-large').getByText('Résultats', { exact: true }).click(); await attendre(p);
    ok(await p.locator('.ligne').filter({ hasText: 'Koweït' }).count() === 1, 'Mondial de hand : match de la France (noms de pays en français)');
    // « Résultats » vient d'être choisi sur une autre fiche. Chaque fiche s'ouvre pourtant là où il y a quelque chose à lire.
    const rubrique = () => p.locator('.segment-large [aria-pressed="true"]').textContent();
    await p.goto(BASE + '#competition-six_nations_f'); await attendre(p);
    ok(await rubrique() === 'Calendrier' && await p.locator('.ligne').count() === 5, 'compétition pas commencée : la fiche s’ouvre sur « Calendrier »');
    await p.goto(BASE + '#competition-magnus'); await attendre(p);
    ok(await rubrique() === 'Résultats', 'compétition en cours : la dernière rubrique choisie est gardée');
    await p.locator('.segment-large').getByText('Calendrier', { exact: true }).click(); await attendre(p);
    await p.goto(BASE + '#competition-championnat_nations'); await attendre(p);
    ok(await rubrique() === 'Résultats' && await p.locator('.ligne').count() === 7, 'compétition finie : la fiche s’ouvre sur « Résultats »');
    await p.locator('.segment-large').getByText('Calendrier', { exact: true }).click(); await attendre(p);
    ok(await rubrique() === 'Calendrier' && await p.getByText('Pas de date à venir publiée.').count() === 1, 'compétition finie : « Calendrier » touché à la main est respecté');
    const publie = fs.readFileSync(path.join(RACINE, 'data', 'sports', 'hockey.json'), 'utf8');
    ok(!/logo|hockeynet|participant/i.test(publie), 'fichier publié : ni logo ni identifiant interne de la fédération');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 octies. Ski et cyclisme séparés en 6 sports (étape 13) : anciens réglages, résultats FIS et UCI');
  {
    // Réglages enregistrés avant le 19/12 : « ski » et « cyclisme » convertis une fois, sans perdre de suivi.
    const ancien = await page(nav, devices['iPhone 13'], { ...PREFS, sports: ['ski', 'cyclisme', 'foot'],
      suivis: ['edf-ski-f', 'ski:camille-roussel', 'ski:alexis-fictif', 'cyclisme:julien-fictif', 'hockey:rapaces-de-gap'] });
    await ancien.goto(BASE + '#suivis'); await attendre(ancien);
    const conv = await ancien.evaluate((c) => JSON.parse(localStorage.getItem(c)), CLE);
    ok(conv.suivis.join(',') === 'edf-ski_alpin-f,edf-biathlon-f,biathlon:camille-roussel,ski_alpin:alexis-fictif,cyclisme_route:julien-fictif,hockey:rapaces-de-gap',
      `anciens suivis convertis vers le bon sport (${conv.suivis.join(', ')})`);
    ok(await ancien.getByText('Camille Roussel').count() > 0 && await ancien.getByText('Alexis Fictif').count() > 0, 'Mes favoris : les athlètes convertis sont toujours là');
    ok(ancien.erreurs.length === 0, 'conversion sans erreur' + (ancien.erreurs.length ? ' : ' + ancien.erreurs.join(' | ') : ''));
    await ancien.context().close();

    const p = await page(nav, devices['iPhone 13'], PREFS);
    await p.goto(BASE + '#agenda'); await attendre(p); await afficher(p, 'Tous les sports');
    await p.getByRole('button', { name: 'Voir autre chose', exact: true }).click(); await attendre(p);
    const tuiles = await p.locator('.autre-chose .tuile-choix').allTextContents();
    ok(['Vélo route', 'Cyclocross', 'VTT', 'Tous les sports', 'Cyclisme', 'Ski et biathlon'].every((n) => tuiles.includes(n)), `« + » : chaque sport, puis les familles de plusieurs sports (${tuiles.join(', ')})`);
    await p.locator('.autre-chose').getByRole('button', { name: 'Cyclisme', exact: true }).click(); await attendre(p);
    const titreRangee = () => p.locator('.puce-sport.actif').textContent();
    ok(await titreRangee() === 'Cyclisme', 'une famille entière se choisit d’un geste');
    await voir(p, 'Cyclocross');
    ok(await titreRangee() === 'Cyclocross' && (await p.locator('main').textContent()).length > 50, 'un sport de la famille se choisit');
    await p.goto(BASE + '#epreuve-fis%3A900101'); await attendre(p);
    ok(await p.locator('h1').textContent() === 'Géant femmes' && await p.locator('section.classement table').first().locator('tbody tr').count() === 30,
      'ski alpin (FIS) : fiche d’une course avec les 30 premiers');
    ok(await p.locator('section.classement tr.fr').first().textContent().then((x) => x.includes('Romane Mirande')), 'ski alpin : la Française est mise en avant');
    await p.goto(BASE + '#epreuve-uci%3Ar710101'); await attendre(p);
    ok(await p.locator('h1').textContent() === 'Tour de France' && await p.getByText('Tadej Champion').count() > 0, 'route (UCI) : classement final du Tour de France');
    await p.goto(BASE + '#epreuve-uci%3Ar720101'); await attendre(p);
    ok(await p.locator('h1').textContent() === 'Coupe du monde de VTT · XCO · Élite hommes', 'VTT (UCI) : fiche d’une course de cross-country');
    await p.goto(BASE + '#competition-vtt_cdm'); await attendre(p);
    ok(await p.getByText(/Downhill|descente/i).count() === 0, 'VTT : aucune course de descente');
    const vtt = fs.readFileSync(path.join(RACINE, 'data', 'sports', 'vtt.json'), 'utf8');
    const ski = fs.readFileSync(path.join(RACINE, 'data', 'sports', 'ski_alpin.json'), 'utf8');
    ok(!/BirthDate|Bib|EQUIPE FICTIVE|DHI|SCRIPT/i.test(vtt) && !/JURY|1999|6531|script/i.test(ski),
      'fichiers publiés : ni date de naissance, ni dossard, ni jury, ni code FIS, ni course piégée');
    const biathletes = JSON.parse(fs.readFileSync(path.join(RACINE, 'data', 'athletes', 'biathlon.json'), 'utf8')).athletes;
    ok(biathletes.some((x) => x.nation !== 'FRA'), 'biathlon : les étrangers classés dans les 30 premiers peuvent être suivis');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 nonies. Simplification (étape 14) : familles de sports, championnats amateurs cachés, programme TV à vérifier');
  {
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: [...PREFS.suivis, 'hand:gap-handball'] });
    await p.goto(BASE + '#agenda'); await attendre(p); await afficher(p, 'Tous les sports');
    ok(await p.getByText('Frontignan Thau Handball N3').count() === 0, 'Agenda : un match amateur est caché par défaut');
    ok(await p.getByText('Gap Handball').count() > 0, 'Agenda : le match amateur de mon club favori reste affiché');
    await filtrer(p, /amateurs : masqués/);
    ok(await p.getByText('Frontignan Thau Handball N3').count() > 0, 'le bouton « Championnats amateurs » les affiche');
    await p.goto(BASE + '#suivis'); await attendre(p);
    ok(await p.getByText(/Mes sports|premier écran/).count() === 0 && (await p.locator('main h2').allTextContents()).join('|') === 'Installer l’appli|Partager l’appli|Affichage|Mes données|À propos', 'Mes favoris : plus de choix des sports, les rubriques sous les cartes');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 decies. Première division seulement (étape 15) : coupes, classement de Ligue 1, suivis d’équipes disparues');
  {
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: ['foot:dijon', 'comp:ligue2', 'rugby:pro-d2-fantome', 'edf-foot-h'] });
    await p.goto(BASE + '#competition-ligue1'); await attendre(p);
    await p.getByText('Classement', { exact: true }).first().click(); await attendre(p);
    const ligne = p.locator('section.classement tr').filter({ hasText: 'Paris Saint-Germain' });
    ok(await ligne.count() === 1 && (await ligne.textContent()).includes('35') && (await ligne.textContent()).includes('11 V · 2 N · 1 D'),
      'Ligue 1 : classement de la saison en cours (points, victoires, nuls, défaites)');
    await p.goto(BASE + '#competition-ligue_des_champions'); await attendre(p);
    await p.getByText('Calendrier', { exact: true }).first().click(); await attendre(p);  // l'onglet « Classement » reste choisi d'une fiche à l'autre
    ok(await p.getByText('Arsenal').count() > 0 && await p.getByText('Bayern Munich').count() === 0, 'Ligue des champions : seulement les matchs d’un club de Ligue 1');
    await p.goto(BASE + '#competition-coupe_de_france'); await attendre(p);
    await p.getByText('Calendrier', { exact: true }).first().click(); await attendre(p);
    ok(await p.getByText('US Concarneau').count() > 0 && await p.getByText('FC Exemple Amateur').count() === 0, 'Coupe de France : les clubs amateurs entre eux sont absents');
    for (const ecran of ['#accueil', '#agenda', '#resultats', '#suivis', '#equipe-foot%3Adijon', '#competition-ligue2', '#favori-tous']) {
      await p.goto(BASE + ecran); await attendre(p);
      ok((await p.locator('main').textContent()).length > 20, `suivi d’une équipe ou compétition disparue (Ligue 2, Pro D2) : ${ecran} s’affiche`);
    }
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 duodecies. Classements individuels : biathlon, ski, cyclocross');
  {
    const suivis = ['biathlon:camille-roussel', 'ski_alpin:alexis-fictif', 'edf-ski_alpin-f', 'comp:cyclocross_cdm', 'biathlon:anna-inconnue', 'comp:f1'];
    const p = await page(nav, devices['iPhone 13'], { ...PREFS, suivis });
    const cartes = p.locator('.carte-classement');
    const titres = async () => (await cartes.locator('h2').allTextContents()).join('|');
    const noms = (x) => x.locator('.tableau-nom').evaluateAll((l) => l.map((y) => y.firstChild.textContent));
    await p.goto(BASE + '#resultats'); await attendre(p); await attendre(p);
    ok(await titres() === ['Coupe du monde de biathlon · Femmes', 'Coupe du monde de ski alpin · Françaises', 'Coupe du monde de ski alpin · Hommes', 'Coupe du monde de cyclocross · Femmes', 'Coupe du monde de cyclocross · Hommes', 'Championnat du monde de F1 · Pilotes'].join('|'), `Mes favoris : une carte par classement (${await titres()})`);
    ok(await cartes.first().locator('tr.mien').count() === 1 && (await noms(cartes.first())).join() === 'Ingrid Lundberg,Anna Keller,Camille Roussel,Léa Boyer,Elin Nordin', 'athlète favorite : cinq lignes, elle est au milieu et en couleur');
    ok((await noms(cartes.nth(1))).join() === 'Léa Essai,Romane Mirande' && (await cartes.nth(1).locator('.pos').allTextContents()).join() === '1,3', 'équipe de France d’un sport individuel : ses mieux classées, avec leur vraie place');
    ok((await cartes.nth(2).locator('.pos').allTextContents()).pop() === '57', 'athlète loin au classement : sa vraie place');
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'la page ne déborde pas');
    await cartes.nth(2).locator('.lien-suite').click(); await attendre(p); await attendre(p);
    const choix = p.getByRole('group', { name: 'Femmes ou hommes' });
    ok(await choix.locator('.actif').textContent() === 'Hommes' && await p.locator('section.classement').count() === 1 && await p.locator('section.classement tr.mien').count() === 1, '« Classement complet » : le tableau Hommes, mon athlète en couleur');
    await choix.getByRole('button', { name: 'Femmes' }).focus(); await p.keyboard.press('Enter'); await attendre(p);
    ok(await p.locator('section.classement h2').textContent() === 'Femmes' && (await noms(p.locator('section.classement'))).includes('Maria Rosa D\'Exemple'), 'bouton « Femmes », au clavier : l’autre tableau');
    ok((await choix.locator('button').evaluateAll((l) => l.map((x) => x.getBoundingClientRect().height))).every((x) => x >= 44), 'boutons assez grands pour le doigt');
    await p.goto(BASE + '#competition-biathlon_cdm'); await attendre(p); await attendre(p);
    ok(await choix.locator('.actif').textContent() === 'Femmes' && await p.locator('section.classement tbody tr').count() === 31, 'biathlon : s’ouvre sur le tableau de ma favorite, 30 premières et les Françaises');
    await p.goto(BASE + '#competition-saut_cdm'); await attendre(p); await attendre(p);
    ok(await choix.count() === 0 && await p.locator('section.classement').count() === 1, 'un seul tableau publié : pas de bouton inutile');
    await p.goto(BASE + '#competition-f1'); await attendre(p); await attendre(p);
    ok(await choix.count() === 0 && await p.locator('section.classement').count() === 2, 'F1 : pilotes et constructeurs l’un sous l’autre, comme avant');
    await p.goto(BASE + '#athlete-biathlon:camille-roussel'); await attendre(p); await attendre(p);
    ok(await cartes.count() === 1 && await cartes.locator('tr.mien').count() === 1, 'fiche d’une athlète : son classement');
    await p.goto(BASE + '#equipe-edf-biathlon-f'); await attendre(p); await attendre(p);
    ok(await titres() === 'Coupe du monde de biathlon · Françaises' && await cartes.locator('tbody tr').count() === 3, 'fiche de l’équipe de France : les Françaises au classement');
    await p.goto(BASE + '#epreuve-fis:900102'); await attendre(p); await attendre(p);
    ok(await p.locator('main .direct').textContent() === 'Course annulée' && await p.getByText('Où regarder').count() === 0, 'course annulée : c’est écrit, sans chaîne TV');
    await p.goto(BASE + '#competition-saut_cdm'); await attendre(p); await attendre(p); await p.getByRole('button', { name: 'Calendrier', exact: true }).click(); await attendre(p);
    ok((await p.locator('.ligne .case').allTextContents()).length === 2 && !/\d:\d/.test((await p.locator('.ligne .case').allTextContents()).join()), 'saut à ski : deux courses à venir, sans heure inventée');
    await p.goto(BASE + '#competition-ski_alpin_cdm'); await attendre(p); await attendre(p);
    ok(/Courchevel/.test(await p.locator('main').textContent()) && /Flachau/.test(await p.locator('main').textContent()), 'deux « Slalom femmes » la même saison : les deux courses sont là');
    await p.goto(BASE + '#athlete-ski_nordique:richard-jouve'); await attendre(p); await attendre(p);
    ok(await cartes.count() === 0, 'athlète absent du classement : rien n’est affiché');
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
    await p.context().close();
  }

  console.log('6 terdecies. Partage avec les amis : installer, envoyer le lien');
  {
    // iPhone, premier lancement dans Safari : installer d'abord
    const c = await nav.newContext(devices['iPhone 13']); await c.clock.setFixedTime(new Date(DATE_DU_TEST));
    await c.addInitScript(() => { Object.defineProperty(navigator, 'standalone', { value: false }); Object.defineProperty(navigator, 'maxTouchPoints', { value: 5 });
      navigator.share = async (x) => { window.partage = x; }; });
    const p = await c.newPage(); const erreurs = []; p.on('pageerror', (e) => erreurs.push(e.message)); p.on('console', (m) => { if (m.type() === 'error') erreurs.push(m.text()); });
    await p.goto(BASE); await attendre(p); await attendre(p);
    const titres = async (q) => (await q.locator('main h2').allTextContents());
    ok((await titres(p))[0] === 'Installer l’appli' && /Sur l’écran d’accueil/.test(await p.locator('.installer').textContent()) && /dans l’appli installée/.test(await p.locator('.installer').textContent()), 'iPhone, premier lancement : installer passe avant les favoris');
    await p.getByRole('button', { name: 'Envoyer à un ami' }).click(); await attendre(p);
    const envoi = await p.evaluate(() => window.partage);
    ok(envoi && envoi.url === BASE.replace(/#.*$/, '') && Object.keys(envoi).sort().join() === 'title,url', '« Envoyer à un ami » : seulement le nom et l’adresse, jamais les favoris');
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth) && erreurs.length === 0, 'la page ne déborde pas, sans erreur' + erreurs.join(' | '));
    await c.close();
    // iPhone, appli déjà installée : rien à installer
    const c2 = await nav.newContext(devices['iPhone 13']); await c2.clock.setFixedTime(new Date(DATE_DU_TEST)); await c2.addInitScript(() => Object.defineProperty(navigator, 'standalone', { value: true }));
    const p2 = await c2.newPage(); await p2.goto(BASE); await attendre(p2); await attendre(p2);
    ok(!(await titres(p2)).includes('Installer l’appli') && (await titres(p2))[0] === 'Quelles équipes aimez-vous ?', 'appli déjà installée : plus d’aide à l’installation');
    await c2.close();
    // Android : le menu, puis le bouton dès que Chrome le permet ; la saisie en cours n'est pas perdue
    const a = await page(nav, devices['Pixel 7'], { ...PREFS, suivis: [] });
    await a.goto(BASE + '#suivis'); await attendre(a); await attendre(a);
    ok(/Installer l’application/.test(await a.locator('.installer').textContent()) && !/Safari/.test(await a.locator('.installer').textContent()), 'Android : les étapes de Chrome');
    await a.locator('input[type=search]').fill('g');
    await a.evaluate(() => { const e = new Event('beforeinstallprompt'); e.prompt = async () => { window.demande = 1; }; e.userChoice = Promise.resolve({ outcome: 'accepted' }); window.dispatchEvent(e); });
    ok(await a.locator('input[type=search]').inputValue() === 'g', 'l’invitation de Chrome ne coupe pas une saisie');
    await a.locator('.installer').getByRole('button', { name: 'Installer l’appli' }).click(); await attendre(a);
    ok(await a.evaluate(() => window.demande) === 1, 'Android : « Installer l’appli » ouvre la demande de Chrome');
    await a.evaluate(() => window.dispatchEvent(new Event('appinstalled')));
    ok(a.erreurs.length === 0, 'sans erreur' + a.erreurs.join(' | '));
    const cdp = await a.context().newCDPSession(a);
    const refus = (await cdp.send('Page.getInstallabilityErrors')).installabilityErrors.map((x) => x.errorId).filter((x) => x !== 'in-incognito');
    ok(refus.length === 0, 'Chrome juge l’appli installable' + (refus.length ? ' : ' + refus.join(', ') : ''));
    await a.context().close();
    const page0 = fs.readFileSync(path.join(RACINE, 'index.html'), 'utf8');
    ok(['og:title', 'og:description', 'og:image', 'og:url'].every((x) => page0.includes(`property="${x}"`)) && !/og:image" content="(?!https:\/\/jcdejoannis-cpu\.github\.io\/jayclem-sports\/)/.test(page0), 'aperçu du lien : titre, phrase et image de ce site');
  }

  console.log('6 quaterdecies. Logo « Élan » et couleurs « Nuit et citron »');
  {
    const taille = (f) => { const b = fs.readFileSync(path.join(RACINE, f)); return `${b.readUInt32BE(16)}x${b.readUInt32BE(20)}`; };
    const page0 = fs.readFileSync(path.join(RACINE, 'index.html'), 'utf8');
    const manif = JSON.parse(fs.readFileSync(path.join(RACINE, 'manifest.json'), 'utf8'));
    const sw = fs.readFileSync(path.join(RACINE, 'sw.js'), 'utf8');
    ok(manif.icons.every((i) => taille(i.src) === i.sizes && sw.includes(`'./${i.src}'`)) && manif.icons.some((i) => i.purpose === 'maskable'), 'icônes : à la bonne taille, gardées hors ligne, avec une version pour les icônes rondes d’Android');
    const apple = page0.match(/apple-touch-icon" href="([^"]+)"/)[1]; const favicon = page0.match(/rel="icon" href="([^"]+)"/)[1];
    const apercu = page0.match(/og:image" content="https:\/\/jcdejoannis-cpu\.github\.io\/jayclem-sports\/([^"]+)"/)[1];
    ok(taille(apple) === '180x180' && taille(favicon) === '32x32' && taille(apercu) === '1200x630' && fs.statSync(path.join(RACINE, apercu)).size < 300000, 'icône de l’iPhone, de l’onglet et image d’aperçu du lien');
    for (const [nom, appareil, theme, classe] of [['téléphone, sombre', devices['iPhone 13'], 'sombre', 'logo-mobile'], ['petit téléphone, clair', { ...devices['iPhone SE'], viewport: { width: 320, height: 568 } }, 'clair', 'logo-mobile'], ['ordinateur, clair', { viewport: { width: 1200, height: 800 } }, 'clair', 'logo-ordi']]) {
      const p = await page(nav, appareil, { ...PREFS, theme });
      for (const ecran of ['agenda', 'resultats', 'suivis']) {
        await p.goto(BASE + '#' + ecran); await attendre(p);
        const vu = await p.evaluate((c) => { const l = document.querySelector('.' + c); const r = l.getBoundingClientRect(); const t = document.querySelector('.titre-1'); const b = document.querySelector('.entete-boutons');
          return { nom: l.getAttribute('aria-label'), l: r.width, coupe: t.scrollWidth > t.clientWidth + 1 || t.getClientRects().length > 1 || t.offsetHeight > 40, touche: r.right > t.getBoundingClientRect().left && c === 'logo-mobile', bouton: t.getBoundingClientRect().right > b.getBoundingClientRect().left + 1, deborde: document.documentElement.scrollWidth > innerWidth }; }, classe);
        ok(vu.nom === 'JayClem Sports' && vu.l > 80 && !vu.coupe && !vu.touche && !vu.bouton && !vu.deborde, `${nom}, ${ecran} : le logo avec le nom complet, le titre tient à côté` + (vu.coupe || vu.touche || vu.bouton || vu.deborde ? JSON.stringify(vu) : ''));
      }
      ok(p.erreurs.length === 0, 'sans erreur' + p.erreurs.join(' | '));
      await p.context().close();
    }
  }

  console.log('6 quindecies. Lignes claires : mois, nom et dessin du sport');
  {
    const MOIS = /(janv|févr|mars|avr|mai|juin|juil|août|sept|oct|nov|déc)/;
    const p = await page(nav, devices['iPhone SE'], { ...PREFS, suivis: [...PREFS.suivis, 'comp:cyclocross_cdm', 'edf-ski_alpin-f'] });
    await p.goto(BASE + '#agenda'); await attendre(p);
    const sansMois = () => p.locator('.case-petite').evaluateAll((l, re) => l.map((x) => x.textContent).filter((t) => !/auj\.|ce soir/.test(t) && !new RegExp(re).test(t)), MOIS.source);
    for (const [ecran, nom] of [['agenda', 'Agenda'], ['resultats', 'Résultats']]) {
      await p.locator('a.onglet', { hasText: nom }).click(); await attendre(p);
      for (const vue of ['Mes favoris', 'Tous les sports']) {
        if (vue === 'Tous les sports') await afficher(p, vue);
        const n = await p.locator('.ligne').count(); const oublis = await sansMois();
        ok(n > 0 && oublis.length === 0, `${nom}, ${vue} : le mois sur les ${n} dates` + (oublis.length ? ' : ' + oublis.join(', ') : ''));
        ok(await p.locator('.ligne').evaluateAll((l) => l.every((x) => x.querySelector('.nom-sport').textContent.length > 2 && x.querySelector('.case-sport svg').getAttribute('viewBox') === '0 0 96 96')), `${nom}, ${vue} : le nom et le dessin du sport sur chaque ligne`);
      }
      await p.locator('.puce-favoris').click(); await attendre(p);
      ok(await p.evaluate(() => [...document.querySelectorAll('.case-petite')].every((c) => c.scrollWidth <= c.clientWidth + 1) && document.documentElement.scrollWidth <= innerWidth), `${ecran} : aucune date ne dépasse de sa case`);
    }
    const sports = await p.locator('.rangee .puce:not(.puce-favoris)').evaluateAll((l) => l.map((x) => [(x.querySelector('.puce-nom-sport') || {}).textContent, x.getAttribute('aria-label'), x.scrollHeight <= x.clientHeight + 1]));
    ok(sports.length === 8 && sports.every(([s, , tient]) => s && tient) && sports[0][0] === 'Hockey' && sports.map((x) => x[1]).includes('Équipe de France de football, Football'), 'rangée du haut : le nom du sport sous chaque favori (' + sports.map((x) => x[0]).join(', ') + ')');
    const couleurs = await p.evaluate(() => ['.nom-sport', '.titre-1', '.coeur.actif'].map((c) => getComputedStyle(document.querySelector(c)).color));
    ok(new Set(couleurs).size === 3, 'le nom du sport a sa propre couleur');
    await p.goto(BASE + '#equipe-hockey:rapaces-de-gap'); await attendre(p);
    ok((await sansMois()).length === 0 && await p.locator('.nom-sport').count() === 0, 'fiche : le mois partout, sans répéter le nom du sport');
    await p.goto(BASE + '#suivis'); await attendre(p);
    ok(await p.locator('.resume-favori .nom-sport').count() === await p.locator('.resume-favori').count() && await p.locator('.resume-quand').evaluateAll((l, re) => l.every((x) => /auj\./.test(x.textContent) || new RegExp(re).test(x.textContent)), MOIS.source), 'Mes favoris : le nom du sport et le mois sur chaque carte');
    ok(await p.getByRole('heading', { name: 'Idées à ajouter' }).count() === 0, 'Mes favoris : plus d’idées à ajouter');
    const dates = await p.evaluate(async () => { const o = await import('./js/outils.js'); const t = new Date('2026-12-24T12:00Z'); return [o.jourCourt(new Date('2027-01-02T14:00Z'), t), o.jourCourt(new Date('2026-12-28T19:00Z'), t), o.jourCourt(new Date('2026-12-24T19:00Z'), t), o.plageDates('2028-07-12T00:00:00Z', '2028-07-28T00:00:00Z', t), o.plageDates('2026-12-30T00:00:00Z', '2027-01-02T00:00:00Z', t)]; });
    ok(dates.join('|') === 'sam. 2 janv.|lun. 28 déc.|auj.|12–28 juil. 2028|30 déc. – 2 janv.', 'dates : passage en janvier, année écrite quand c’est loin' + ' (' + dates.join('|') + ')');
    ok(p.erreurs.length === 0, 'sans erreur' + p.erreurs.join(' | '));
    await p.context().close();
    const q = await page(nav, devices['iPhone 13'], { ...PREFS, suivis: [] });
    await q.goto(BASE + '#suivis'); await attendre(q);
    ok(await q.getByRole('heading', { name: 'Idées à ajouter' }).count() === 1 && await q.locator('.ligne-favori').count() >= 5, 'sans aucun favori : les idées aident à commencer');
    await q.context().close();
  }

  console.log('6 undecies. Contenus 2027 (étape 16) : Six Nations, natation');
  {
    const p = await page(nav, devices['iPhone 13'], PREFS);
    await p.goto(BASE + '#competition-six_nations'); await attendre(p);
    await p.getByText('Calendrier', { exact: true }).first().click(); await attendre(p);
    ok(await p.getByText('Irlande').count() > 0 && await p.getByText('Ireland').count() === 0, 'Six Nations : France – Irlande à venir, noms en français');
    await p.goto(BASE + '#competition-natation_mondiaux'); await attendre(p);
    ok(await p.getByText(/Mondiaux de natation \(dates de tous les sports aquatiques\)/).count() > 0, 'natation : les Mondiaux de Budapest sont annoncés');
    await p.goto(BASE + '#resultats'); await attendre(p); await voir(p, 'Natation');
    ok(await p.getByText('200 m papillon hommes').count() > 0 && await p.getByText('Hugo Martel').count() > 0, 'Résultats : course de natation avec le podium');
    ok(await p.getByText(/juniors|Junior|World Cup/).count() === 0, 'natation : ni juniors ni Coupe du monde');
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'aucun débordement en largeur');
    if (process.env.CAPTURE) await p.screenshot({ path: process.env.CAPTURE });
    ok(p.erreurs.length === 0, 'sans erreur' + (p.erreurs.length ? ' : ' + p.erreurs.join(' | ') : ''));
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
    const maj = () => p.locator('.pied').textContent();
    SERVEUR.genere = '2027-02-03T08:00:00Z';
    await p.reload(); await attendre(p);
    ok((await maj()).includes('3 février'), 'de nouvelles données en ligne : visibles dès la première ouverture');
    SERVEUR.genere = '2027-02-04T08:00:00Z'; SERVEUR.retard = 8000;
    await p.reload(); await p.waitForTimeout(4500);
    ok(await p.locator('.ligne').count() > 0 && (await maj()).includes('3 février'), 'réseau très lent : les dernières données connues s’affichent quand même');
    SERVEUR.genere = null; SERVEUR.retard = 0;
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
