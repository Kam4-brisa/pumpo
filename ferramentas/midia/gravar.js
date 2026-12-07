// Grava os vídeos da landing e do tour a partir do app de verdade (conta de demonstração do seed.js).
//   node ferramentas/midia/gravar.js [video...] [--lang pt,en] [--so-captura] [--so-render] [--quadros 0,5.2,9]
// 1) captura: abre o app no idioma, faz o roteiro de cliques e salva prints (2x) em .work/plates/<video>/<lang>/
// 2) render: monta cada quadro no palco.html (função do tempo), tira print e manda para o ffmpeg
const fs = require('fs');
const path = require('path');
const { spawn, execFileSync } = require('child_process');
const { abrirNavegador, novoContexto, logar, esperar, BASE, WORK, AQUI, PY } = require('./comum');
const D = require('./demo');

const RAIZ = path.resolve(AQUI, '..', '..');
const PLATES = path.join(WORK, 'plates');
const VIDEOS = ['painel', 'painel-vertical', 'dieta', 'avaliacao', 'ia'];
const FPS = 30;

function ffmpegBin() {
  try { execFileSync('ffmpeg', ['-version'], { stdio: 'ignore' }); return 'ffmpeg'; } catch (e) {}
  return execFileSync(PY, ['-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], { encoding: 'utf8' }).trim();
}

// ---------------- captura ----------------
function kit(page, pasta, plates = {}) {
  const k = {
    page, plates,
    caminho: nome => path.join(pasta, nome + '.png'),
    registrar(nome, w, h, cel = false) { plates[nome] = { src: 'file://' + path.join(pasta, nome + '.png'), w, h, cel }; },
    // print da página: inteira (fullPage) ou só a janela. Guarda o tamanho em px de CSS.
    async salvar(nome, { cheia = false, cel = false } = {}) {
      const arq = path.join(pasta, nome + '.png');
      await page.screenshot({ path: arq, fullPage: cheia, animations: 'disabled', caret: 'hide' });
      const dims = await page.evaluate(c => c ? [document.documentElement.scrollWidth, document.documentElement.scrollHeight] : [innerWidth, innerHeight], cheia);
      plates[nome] = { src: 'file://' + arq, w: dims[0], h: cel && !cheia ? dims[1] : dims[1], cel };
      return plates[nome];
    },
    // retângulo de um elemento em px de CSS da página (com a rolagem, para prints de página inteira)
    async rect(alvo, { pagina = true } = {}) {
      const r = await page.evaluate(([a, pg]) => {
        const el = typeof a === 'string' ? document.querySelector(a) : null;
        if (!el) return null;
        const b = el.getBoundingClientRect();
        return [b.left + (pg ? scrollX : 0), b.top + (pg ? scrollY : 0), b.width, b.height];
      }, [alvo, pagina]);
      if (!r) throw new Error('não achei ' + alvo);
      return r.map(v => Math.round(v));
    },
    // marca um elemento com data-alvo para achar depois com rect('[data-alvo=...]')
    async marcar(nome, fn, arg) {
      const ok = await page.evaluate(([n, src, a]) => { const el = new Function('a', src)(a); if (el) el.dataset.alvo = n; return !!el; }, [nome, `return (${fn})(a)`, arg]);
      if (!ok) throw new Error('marcar: não achei ' + nome);
      return `[data-alvo="${nome}"]`;
    },
  };
  return k;
}

async function capturar(video, lang, browser) {
  const mod = require(`./videos/${video}`);
  const pasta = path.join(PLATES, video, lang);
  fs.mkdirSync(pasta, { recursive: true });
  const { ctx, page } = await logar(browser, lang, { largura: mod.largura || 1440, altura: mod.altura || 900, escala: 2 });
  const k = kit(page, pasta);
  k.lang = lang;
  k.demo = D;
  // app do aluno no celular, no mesmo idioma
  k.celular = async () => {
    const c = await novoContexto(browser, { lang, largura: 390, altura: 844, escala: 2, celular: true });
    const p = await c.newPage();
    return { ctx: c, page: p, k: kit(p, pasta, k.plates) };
  };
  const meta = await mod.capturar(k, { BASE, esperar });
  const plates = { ...k.plates, ...(meta.platesExtras || {}) };
  delete meta.platesExtras;
  fs.writeFileSync(path.join(pasta, 'meta.json'), JSON.stringify({ plates, meta }, null, 1));
  await ctx.close();
}

// ---------------- render ----------------
async function renderizar(video, lang, browser, { quadros } = {}) {
  const mod = require(`./videos/${video}`);
  const pasta = path.join(PLATES, mod.captura || video, lang);
  const { plates, meta } = JSON.parse(fs.readFileSync(path.join(pasta, 'meta.json'), 'utf8'));
  const roteiro = mod.roteiro({ plates, meta, lang, L: require('./legendas')(lang) });
  roteiro.lang = lang;
  roteiro.plates = plates;
  const h = roteiro.formato === 'h';
  const W = h ? 1920 : 1080, H = h ? 1080 : 1920;
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.error('palco:', e.message));
  await page.goto('file://' + path.join(AQUI, 'palco.html'));
  await page.evaluate(r => carregar(r), roteiro);

  if (quadros) {  // só alguns quadros para conferir
    for (const t of quadros) {
      await page.evaluate(t => quadro(t), t);
      await page.screenshot({ path: path.join(WORK, `quadro_${video}_${lang}_${t}.png`) });
    }
    await ctx.close();
    return;
  }

  const saida = path.join(RAIZ, 'static', 'video', lang === 'pt' ? '' : lang, `${video}.mp4`);
  fs.mkdirSync(path.dirname(saida), { recursive: true });
  const [ow, oh] = h ? [1600, 900] : [720, 1280];
  const ff = spawn(ffmpegBin(), ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
    '-vf', `scale=${ow}:${oh}:flags=lanczos`, '-c:v', 'libx264', '-preset', 'slow', '-crf', h ? '28' : '28', '-tune', 'animation',
    '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-movflags', '+faststart', '-an', saida], { stdio: ['pipe', 'inherit', 'inherit'] });
  const total = Math.round(roteiro.dur * FPS);
  const poster = roteiro.poster != null ? Math.round(roteiro.poster * FPS) : null;
  let bufPoster = null;
  for (let i = 0; i < total; i++) {
    // quadro 0 é o pôster (o quadro mais forte e assentado), como pede o /brag: vira a miniatura em todo lugar
    const t = i === 0 && poster != null ? roteiro.poster : i / FPS;
    await page.evaluate(t => quadro(t), t);
    const jpg = await page.screenshot({ type: 'jpeg', quality: 94 });
    if (i === 0 && poster != null) bufPoster = jpg;
    if (!ff.stdin.write(jpg)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 150 === 0) process.stdout.write(`  ${video}/${lang} ${i}/${total}\r`);
  }
  ff.stdin.end();
  await new Promise((ok, erro) => ff.on('close', c => c === 0 ? ok() : erro(new Error('ffmpeg ' + c))));
  // pôster em webp
  if (bufPoster) {
    const jpgArq = path.join(WORK, `poster_${video}_${lang}.jpg`);
    fs.writeFileSync(jpgArq, bufPoster);
    execFileSync(ffmpegBin(), ['-y', '-loglevel', 'error', '-i', jpgArq, '-vf', `scale=${ow}:${oh}:flags=lanczos`, '-c:v', 'libwebp', '-quality', '82', saida.replace(/\.mp4$/, '.webp')]);
  }
  await ctx.close();
  console.log(`  ${path.relative(RAIZ, saida)}  ${(fs.statSync(saida).size / 1024).toFixed(0)} KB`);
}

(async () => {
  const args = process.argv.slice(2);
  const opt = n => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : null; };
  const langs = (opt('--lang') || D.IDIOMAS.join(',')).split(',');
  const quadros = opt('--quadros') ? opt('--quadros').split(',').map(Number) : null;
  const videos = args.filter(a => VIDEOS.includes(a));
  for (const lang of langs) {
    const browser = await abrirNavegador(lang);
    for (const v of videos.length ? videos : VIDEOS) {
      const mod = require(`./videos/${v}`);
      // painel-vertical usa os prints do painel: só captura de novo se ainda não existirem
      const fonte = mod.captura || v;
      const jaTem = fs.existsSync(path.join(PLATES, fonte, lang, 'meta.json'));
      if (!args.includes('--so-render') && (fonte === v || !jaTem)) {
        console.log('captura', fonte, lang);
        await capturar(fonte, lang, browser);
      }
      if (!args.includes('--so-captura')) {
        console.log('render', v, lang);
        await renderizar(v, lang, browser, { quadros });
      }
    }
    await browser.close();
  }
})().catch(e => { console.error(e); process.exit(1); });
