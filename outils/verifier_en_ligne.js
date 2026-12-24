// Vérification de l'appli PUBLIÉE (vraies données), dans un vrai navigateur (Playwright).
// Lancer depuis la racine du projet :
//   node outils/verifier_en_ligne.js https://jcdejoannis-cpu.github.io/jayclem-sports/
// Contrôle : écrans sur iPhone, Android et ordinateur ; politique de sécurité ; aucune requête vers un autre site ;
// en-têtes de sécurité ; fichiers qui ne doivent pas être publiés ; installation et mode hors ligne.
const { chromium, devices } = require('playwright');

const BASE = (process.argv[2] || 'https://jcdejoannis-cpu.github.io/jayclem-sports/').replace(/\/?$/, '/');
const ORIGINE = new URL(BASE).origin;
const CLE = 'jayclem.preferences.v1';
let echecs = 0;
const ok = (cond, msg) => { console.log((cond ? '  ok   ' : '  ÉCHEC ') + msg); if (!cond) echecs += 1; };
const attendre = (p) => p.waitForTimeout(1500);

async function page(nav, options, prefs) {
  const ctx = await nav.newContext(options);
  if (prefs) await ctx.addInitScript(([c, v]) => { if (!sessionStorage.getItem('init')) { localStorage.setItem(c, JSON.stringify(v)); sessionStorage.setItem('init', '1'); } }, [CLE, prefs]);
  const p = await ctx.newPage();
  p.erreurs = []; p.requetes = [];
  p.on('console', (m) => { if (m.type() === 'error') p.erreurs.push(m.text()); });
  p.on('pageerror', (e) => p.erreurs.push(e.message));
  p.on('request', (r) => p.requetes.push(r.url()));
  return p;
}

(async () => {
  // Derrière un relais réseau (variable HTTPS_PROXY), le navigateur de test passe par lui.
  const relais = process.env.HTTPS_PROXY || process.env.https_proxy;
  const nav = await chromium.launch(relais ? { proxy: { server: relais } } : {});
  const brut = await (await nav.newContext()).request;

  console.log(`Appli vérifiée : ${BASE}`);
  console.log('1. Données publiées');
  const index = await (await brut.get(BASE + 'data/index.json')).json();
  const age = (Date.now() - Date.parse(index.genere_le)) / 3600e3;
  ok(age < 7, `données récentes (générées il y a ${age.toFixed(1)} h)`);
  ok(index.rejets === 0 || typeof index.rejets === 'number', `rejets à la collecte : ${index.rejets}`);
  const total = index.sports.reduce((n, s) => n + (s.nombre || 0), 0);
  ok(total > 50, `${total} événements : ` + index.sports.map((s) => `${s.id} ${s.nombre}`).join(', '));
  const equipe = (index.equipes || [])[0];
  const comp = (index.competitions || []).find((c) => c.id === 'ligue1') || (index.competitions || [])[0];

  console.log('2. Rien de privé n\'est publié');
  for (const f of ['.env', '.git/config', 'collector/config.yaml', 'CLAUDE.md', 'data/../../.env']) {
    const r = await brut.get(BASE + f);
    ok(r.status() === 404, `${f} introuvable (${r.status()})`);
  }
  const textes = JSON.stringify(index);
  ok(!/@[a-z0-9-]+\.[a-z]{2,}/i.test(textes), 'aucune adresse e-mail dans les données');
  ok(!/(api[_-]?key|token|secret)/i.test(textes), 'aucune clé dans les données');

  const ev = (await (await brut.get(BASE + 'data/sports/hockey.json')).json()).evenements.concat((await (await brut.get(BASE + 'data/sports/hand.json')).json()).evenements).find((e) => e.statut === 'a_venir');
  if (ev) {
    const cal = await brut.get(`${BASE}data/agenda/${ev.id.replace(/[^a-z0-9_-]/g, '_')}.ics`);
    ok(cal.status() === 200 && /text\/calendar/.test(cal.headers()['content-type'] || '') && (await cal.text()).startsWith('BEGIN:VCALENDAR'), `« Ajouter à mon agenda » : fichier de calendrier servi comme tel (${cal.headers()['content-type']})`);
  }

  const eq = await brut.get(BASE + 'data/agenda/equipes/hockey_rapaces-de-gap.ics');
  const texteEq = await eq.text();
  ok(eq.status() === 200 && /text\/calendar/.test(eq.headers()['content-type'] || '') && texteEq.includes('X-WR-CALNAME:Rapaces de Gap') && texteEq.split('BEGIN:VEVENT').length > 10,
    `« Suivre dans mon calendrier » : calendrier des Rapaces servi (${texteEq.split('BEGIN:VEVENT').length - 1} matchs)`);

  console.log('3. En-têtes et politique de sécurité');
  const accueil = await brut.get(BASE);
  ok(accueil.url().startsWith('https://'), 'servi en https');
  const html = await accueil.text();
  ok(/Content-Security-Policy/.test(html) && /default-src 'self'/.test(html), 'politique de sécurité du contenu stricte (default-src \'self\')');

  const PREFS = { bienvenueFaite: true, sports: index.sports.map((s) => s.id),
    suivis: ['edf-foot-h', 'edf-rugby-h', 'comp:f1', ...(equipe ? [equipe.id] : [])].filter((x) => /^[a-z0-9:_-]+$/.test(x)) };
  const ecrans = ['accueil', 'agenda', 'resultats', 'suivis', 'competition-f1', 'equipe-edf-foot-h', 'equipe-edf-moto-m',
    ...(comp ? ['competition-' + comp.id] : []), ...(equipe ? ['equipe-' + equipe.id] : [])];
  for (const [nom, options] of [['iPhone', devices['iPhone 13']], ['Android', devices['Pixel 7']], ['Ordinateur', { viewport: { width: 1280, height: 800 } }]]) {
    console.log(`4. Écrans (${nom})`);
    const p = await page(nav, options, PREFS);
    for (const e of ecrans) {
      await p.goto(BASE + '#' + e); await attendre(p);
      const titre = (await p.locator('h1').first().textContent()) || '';
      ok(titre && !/introuvable/i.test(titre), `#${e} s'affiche (« ${titre.trim()} »)`);
    }
    await p.goto(BASE + '#agenda'); await attendre(p);
    await p.getByRole('button', { name: 'Voir autre chose' }).click(); await p.getByRole('button', { name: 'Tous mes sports', exact: true }).click(); await attendre(p);
    ok(await p.locator('.coeur').count() > 0, 'des cœurs pour choisir ses favoris');
    ok(await p.locator('.ligne').count() > 0, `l'Agenda « Tous mes sports » contient des matchs ou épreuves (${await p.locator('.ligne').count()})`);
    ok(p.erreurs.length === 0, 'aucune erreur ni blocage de sécurité' + (p.erreurs.length ? ' : ' + p.erreurs.slice(0, 3).join(' | ') : ''));
    const ailleurs = p.requetes.filter((u) => !u.startsWith(ORIGINE));
    ok(ailleurs.length === 0, 'aucune requête vers un autre site' + (ailleurs.length ? ' : ' + ailleurs.slice(0, 3).join(' ') : ''));
    const liens = await p.locator('a[target="_blank"]:not(.lien-agenda)').evaluateAll((as) => as.map((a) => ({ href: a.href, rel: a.rel })));
    ok(liens.every((l) => l.href.startsWith('https://') && /noopener/.test(l.rel) && /noreferrer/.test(l.rel)), `liens externes en https et noopener (${liens.length})`);
    await p.context().close();
  }

  console.log('5. Premier lancement, installation et hors ligne');
  {
    const p = await page(nav, devices['iPhone 13']);
    await p.goto(BASE); await attendre(p);
    ok(/Quelles équipes/.test(await p.locator('h1').first().textContent()), 'premier lancement : une seule question');
    ok(await p.locator('.coche-ligne').count() > 3, `premier lancement : des équipes sont proposées (${await p.locator('.coche-ligne').count()})`);
    const manifeste = await (await brut.get(BASE + 'manifest.json')).json();
    ok(manifeste.name && manifeste.icons.some((i) => i.sizes === '512x512') && manifeste.display === 'standalone', `manifest installable (« ${manifeste.name} »)`);
    const portee = await p.evaluate(async () => { const r = await navigator.serviceWorker.ready; return r.scope; });
    ok(portee === BASE, `service worker actif sur ${portee}`);
    await p.goto(BASE + '#agenda'); await attendre(p);
    await p.context().setOffline(true);
    await p.reload(); await attendre(p);
    ok((await p.locator('h1').first().textContent()) !== null && await p.locator('#contenu').count() === 1, 'l\'appli s\'ouvre sans réseau');
    await p.context().close();
  }

  await nav.close();
  console.log(echecs ? `\n${echecs} vérification(s) en échec.` : '\nToutes les vérifications sont passées.');
  process.exit(echecs ? 1 : 0);
})();
