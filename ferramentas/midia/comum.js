// Peças comuns da gravação: navegador com o tema escuro, CDNs servidas do node_modules local
// (a rede da máquina de gravação pode bloquear cdnjs/jsdelivr), login por idioma e alimentos com nome no idioma.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const { ALIMENTOS } = require('./demo');
const NOVOS = require('./demo_novos');

const AQUI = __dirname;
const WORK = path.join(AQUI, '.work');
const CDN = path.join(WORK, 'cdn', 'node_modules');
const BASE = process.env.PUMPO_URL || 'http://127.0.0.1:5055';
const SENHA = 'demo-pumpo-2026';
// Python usado pelo seed e para achar o ffmpeg (no Windows não existe python3: PYTHON=.venv/Scripts/python.exe)
const PY = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const email = lang => `demo-${lang}@pumpo.app`;

// URL da CDN -> arquivo local (npm i @fortawesome/fontawesome-free@6.4.0 @phosphor-icons/web@2.1.1 chart.js@4.4.1 em .work/cdn)
function arquivoCdn(url) {
  let m;
  if ((m = url.match(/font-awesome\/6\.4\.0\/(.+)$/))) return path.join(CDN, '@fortawesome/fontawesome-free', m[1]);
  if ((m = url.match(/@phosphor-icons\/web@2\.1\.1\/(.+)$/))) return path.join(CDN, '@phosphor-icons/web', m[1]);
  if (/chart(\.js|\.umd)/i.test(url)) return path.join(CDN, 'chart.js/dist/chart.umd.js');
  if ((m = url.match(/html2pdf\.js\/0\.10\.1\/(.+)$/))) return path.join(CDN, 'html2pdf.js/dist', m[1]);
  return null;
}
const TIPOS = { '.css': 'text/css', '.js': 'application/javascript', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.svg': 'image/svg+xml' };

// Onest do Google Fonts servida do @fontsource/onest (latin e latin-ext)
function cssOnest() {
  const pasta = path.join(CDN, '@fontsource/onest/files');
  let css = '';
  for (const peso of [400, 500, 600, 700, 800]) for (const [sub, faixa] of [['latin-ext', 'U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF'],
    ['latin', 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD']]) {
    const f = path.join(pasta, `onest-${sub}-${peso}-normal.woff2`);
    if (fs.existsSync(f)) css += `@font-face{font-family:'Onest';font-style:normal;font-weight:${peso};font-display:block;src:url(data:font/woff2;base64,${fs.readFileSync(f).toString('base64')}) format('woff2');unicode-range:${faixa}}\n`;
  }
  return css;
}
let _cssOnest = null;

// Sem proxy: o Playwright manda até o 127.0.0.1 pelo proxy da máquina. O que vem de fora é servido local (ver novoContexto).
// en-GB no navegador: campo de hora em 24 h (em en-US o "PM" fica cortado no editor); o idioma do app continua en
const LOCALE = { pt: 'pt-BR', en: 'en-GB', es: 'es-ES', zh: 'zh-CN', ja: 'ja-JP', ...NOVOS.LOCALE };
async function abrirNavegador(lang = 'pt') {
  return chromium.launch({ args: ['--font-render-hinting=none', '--allow-file-access-from-files', `--lang=${LOCALE[lang]}`], env: { ...process.env, LANG: LOCALE[lang].replace('-', '_') + '.UTF-8' } });
}

async function novoContexto(browser, { lang = 'pt', largura = 1440, altura = 900, escala = 1, celular = false, estado } = {}) {
  const ctx = await browser.newContext({
    viewport: { width: largura, height: altura }, deviceScaleFactor: escala, colorScheme: 'dark',
    locale: LOCALE[lang], timezoneId: 'America/Sao_Paulo',
    ignoreHTTPSErrors: true, isMobile: celular, hasTouch: celular, storageState: estado,
  });
  // idioma da tela e o card "Primeiros passos" do painel escondido (a conta de exemplo já passou dessa fase)
  await ctx.addInitScript(l => { try { localStorage.setItem('pumpo-lang', l); localStorage.setItem('pumpo-passos-fechado', '1'); } catch (e) {} }, lang);
  await ctx.route(/cdnjs\.cloudflare\.com|cdn\.jsdelivr\.net|unpkg\.com/, async route => {
    const url = route.request().url();
    let arq = arquivoCdn(url);
    // fontes e ícones pedidos com caminho relativo ao CSS
    if (!arq) { const m = url.match(/\/(webfonts|fonts|src\/\w+)\/([^?#]+)/); if (m) arq = [path.join(CDN, '@fortawesome/fontawesome-free/webfonts', m[2]), path.join(CDN, '@phosphor-icons/web', m[1], m[2])].find(f => fs.existsSync(f)); }
    if (arq && fs.existsSync(arq)) return route.fulfill({ status: 200, contentType: TIPOS[path.extname(arq)] || 'application/octet-stream', body: fs.readFileSync(arq) });
    return route.fulfill({ status: 404, body: '' });
  });
  await ctx.route(/fonts\.googleapis\.com|fonts\.gstatic\.com/, route => {
    if (!/googleapis/.test(route.request().url())) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ status: 200, contentType: 'text/css', body: _cssOnest || (_cssOnest = cssOnest()) });
  });
  if (lang !== 'pt') await aliasAlimentos(ctx, lang);
  return ctx;
}

// Nos outros idiomas a base de alimentos aparece com o nome traduzido (mesmos macros e medidas caseiras da TACO)
async function aliasAlimentos(ctx, lang) {
  await ctx.route(/\/api\/get_alimentos/, async route => {
    const r = await route.fetch();
    const base = await r.json();
    const out = {};
    for (const [pt, nomes] of Object.entries(ALIMENTOS)) if (base[pt] && nomes[lang]) out[nomes[lang]] = { ...base[pt], grupo: '' };
    for (const [k, v] of Object.entries(base)) if (!ALIMENTOS[k]) out[k] = v;
    return route.fulfill({ response: r, json: out });
  });
  // a regra de intolerância da anamnese procura termos em português ("queijo", "iogurte"); com os nomes traduzidos,
  // soma os mesmos termos no idioma para o editor marcar os mesmos alimentos
  const TERMOS = { en: ['yogurt', 'cheese', 'milk'], es: ['yogur', 'queso', 'leche'], ...NOVOS.TERMOS_LACTOSE }[lang];
  if (TERMOS) await ctx.route(/\/api\/org\/anamnese_alertas/, async route => {
    const r = await route.fetch();
    const d = await r.json();
    for (const rg of d.regras || []) if ((rg.termos || []).includes('queijo')) rg.termos.push(...TERMOS);
    return route.fulfill({ response: r, json: d });
  });
}

function estadoArquivo(lang) { return path.join(WORK, `estado_${lang}.json`); }

async function logar(browser, lang, opts = {}) {
  const arq = estadoArquivo(lang);
  const ctx = await novoContexto(browser, { lang, ...opts, estado: fs.existsSync(arq) ? arq : undefined });
  const page = await ctx.newPage();
  await page.goto(BASE + '/org_panel');
  if (!page.url().includes('/org_panel')) {
    await page.goto(BASE + '/login');
    const r = await page.evaluate(async ([u, s]) => {
      const f = new URLSearchParams({ username: u, password: s, senha: s });
      const x = await fetch('/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: u, senha: s, password: s }) });
      return x.status;
    }, [email(lang), SENHA]);
    await ctx.storageState({ path: arq });
    await page.goto(BASE + '/org_panel');
  }
  return { ctx, page };
}

const esperar = ms => new Promise(r => setTimeout(r, ms));

module.exports = { BASE, SENHA, PY, WORK, AQUI, email, abrirNavegador, novoContexto, logar, estadoArquivo, esperar };
