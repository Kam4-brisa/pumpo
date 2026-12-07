// Prints da landing e do tour (static/landing/[idioma/]) tirados do app de verdade, conta de demonstração do seed.js.
//   node ferramentas/midia/prints.js [--lang pt,en] [nome...]
// Mesmos tamanhos dos arquivos que a landing e o tour já usam (width/height no HTML).
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { abrirNavegador, novoContexto, logar, esperar, BASE, WORK, AQUI, PY } = require('./comum');
const { horaDemo } = require('./videos/_aluno');
const D = require('./demo');
const L = require('./legendas');

const RAIZ = path.resolve(AQUI, '..', '..');
const TMP = path.join(WORK, 'prints', String(process.pid));  // um por processo: dá para rodar idiomas em paralelo
fs.mkdirSync(TMP, { recursive: true });

function ffmpegBin() {
  try { execFileSync('ffmpeg', ['-version'], { stdio: 'ignore' }); return 'ffmpeg'; } catch (e) {}
  return execFileSync(PY, ['-c', 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'], { encoding: 'utf8' }).trim();
}
function webp(png, lang, nome) {
  const saida = path.join(RAIZ, 'static', 'landing', lang === 'pt' ? '' : lang, nome + '.webp');
  fs.mkdirSync(path.dirname(saida), { recursive: true });
  execFileSync(ffmpegBin(), ['-y', '-loglevel', 'error', '-i', png, '-c:v', 'libwebp', '-quality', '84', '-compression_level', '6', saida]);
  console.log(`  ${path.relative(RAIZ, saida)}  ${(fs.statSync(saida).size / 1024).toFixed(0)} KB`);
}

const SEM_FAB = '.fab-container,[class*="fab-"]{display:none!important}';

async function appAluno(browser, lang, painel, alunoId, { alturaTela = 844 } = {}) {
  const tok = await painel.evaluate(async id => (await (await fetch(`/api/org/link_aluno/${id}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).json()).link.split('/aluno/')[1], alunoId);
  const ctx = await novoContexto(browser, { lang, largura: 390, altura: alturaTela, escala: 2, celular: true });
  const p = await ctx.newPage();
  const hora = horaDemo();
  await p.clock.setFixedTime(hora);
  await ctx.addInitScript(([c, v]) => { try { localStorage.setItem(c, String(v)); sessionStorage.removeItem('aba-aluno'); } catch (e) {} }, ['pumpo_water_' + hora.toISOString().split('T')[0], 1750]);
  await p.goto(`${BASE}/aluno/${tok}`);
  await p.waitForSelector('.bottom-nav');
  await esperar(2500);
  return { ctx, p };
}
const aba = async (p, id) => { await p.evaluate(i => { document.querySelector(`.tab-btn[data-tab="${i}"]`).click(); scrollTo(0, 0); }, id); await esperar(1500); };

const PRINTS = {
  // hero (celular da frente): dieta do dia, com água bebida e os macros
  async 'app-dieta'({ browser, lang, painel, alunoId }) {
    const { ctx, p } = await appAluno(browser, lang, painel, alunoId);
    await p.addStyleTag({ content: SEM_FAB });
    await p.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    await ctx.close();
  },
  // hero (celular de trás): lista de compras da semana
  async 'app-compras'({ browser, lang, painel, alunoId }) {
    const { ctx, p } = await appAluno(browser, lang, painel, alunoId);
    await p.addStyleTag({ content: SEM_FAB });
    await aba(p, 'compras');
    await p.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    await ctx.close();
  },
  // tour: refeições do dia com quantidade e botão de troca
  async 'app-refeicoes'({ browser, lang, painel, alunoId }) {
    const { ctx, p } = await appAluno(browser, lang, painel, alunoId);
    await p.addStyleTag({ content: SEM_FAB });
    await p.evaluate(() => { const h = [...document.querySelectorAll('#tab-dieta .card-header')].find(e => e.querySelector('.meal-time-badge')); if (h) scrollTo(0, h.getBoundingClientRect().top + scrollY - 76); });
    await esperar(400);
    await p.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    await ctx.close();
  },
  // bento e tour: treino no meio, com séries marcadas e um recorde
  async 'app-treino-andamento'({ browser, lang, painel, alunoId }) {
    const { ctx, p } = await appAluno(browser, lang, painel, alunoId);
    await p.addStyleTag({ content: SEM_FAB });
    await aba(p, 'treino');
    await p.evaluate(() => {
      const c = document.querySelector('#workout-cards-container [onclick], #workout-cards-container .workout-select-card, #workout-cards-container > *');
      if (c) c.click();
    });
    await esperar(500);
    await p.evaluate(() => iniciarTreinoOficial());
    await esperar(600);
    await p.evaluate(() => {
      clearInterval(globalTimerInterval);
      tempoGlobalSegundos = 18 * 60 + 42;
      document.getElementById('global-timer-display').innerText = formatarTempo(tempoGlobalSegundos);
      const card = document.querySelector('#treino-content .exercise-card');
      const rows = card.querySelectorAll('.set-row');
      // duas séries na carga de sempre e a terceira acima do recorde
      [0, 1].forEach(i => rows[i].querySelector('.btn-check-set').click());
      const rec = parseFloat(card.dataset.recorde) || 0;
      if (rows[2]) {
        rows[2].querySelector('.carga-input').value = rec ? rec + 2.5 : 42.5;
        rows[2].querySelector('.reps-input').value = 8;
        rows[2].querySelector('.btn-check-set').click();
      }
    });
    // cronômetro de descanso e aviso do recorde ficam na tela (o aviso já sem a animação de entrada)
    await p.evaluate(() => { const card = document.querySelector('#treino-content .exercise-card'); scrollTo(0, card.getBoundingClientRect().top + scrollY - 250); });
    await esperar(1600);
    await p.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    await ctx.close();
  },
  // tour e bento: "Posso trocar o arroz do almoço?" e a resposta do Nutri Virtual
  async 'app-chat'({ browser, lang, painel, alunoId, recorte }) {
    const { ctx, p } = await appAluno(browser, lang, painel, alunoId);
    await p.route(/\/api\/public\/ia\/consultar/, route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ resposta: L(lang).ia.resposta }) }));
    await p.click('.fab-container.right .fab-btn');
    await esperar(600);
    await p.fill('#modal-ai-aluno input, #modal-ai-aluno textarea', D.TEXTOS[lang].feedback[2]);
    await p.click('#btn-enviar-ia');
    await esperar(1500);
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await esperar(300);
    await p.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    // recorte das duas últimas mensagens (740×500 = 370×250 em 2x)
    const r = await p.evaluate(() => {
      const bs = [...document.querySelectorAll('#chat-area > div')].slice(-2);
      const a = bs[0].getBoundingClientRect(), b = bs[bs.length - 1].getBoundingClientRect();
      return { x: Math.max(0, (innerWidth - 370) / 2), y: Math.max(0, Math.min(a.top - 14, b.bottom - 250 + 14)), width: 370, height: 250 };
    });
    await p.screenshot({ path: path.join(TMP, 'recorte.png'), clip: r, animations: 'disabled' });
    await ctx.close();
    return { extra: [['recorte.png', 'app-chat-recorte']] };
  },
  // tour: a própria evolução no app
  async 'app-evolucao'({ browser, lang, painel, alunoId }) {
    const { ctx, p } = await appAluno(browser, lang, painel, alunoId);
    await p.addStyleTag({ content: SEM_FAB });
    await aba(p, 'evolucao');
    await esperar(1500);
    await p.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    await ctx.close();
  },
  // tour: ficha de treino (1600×970)
  async 'painel-treino'({ browser, lang, alunoId }) {
    const { ctx, page } = await logar(browser, lang, { largura: 1280, altura: 776, escala: 1.25 });
    await ctx.addInitScript(() => { try { localStorage.setItem('pumpo-ana-aberto', '0'); } catch (e) {} });
    await page.goto(`${BASE}/treino?aluno_id=${alunoId}`);
    await page.waitForSelector('.workout-card');
    await esperar(1500);
    await page.evaluate(() => { const t = document.querySelector('.ed-toolbar') || document.querySelector('.workout-card'); scrollTo(0, Math.max(0, t.getBoundingClientRect().top + scrollY - 14)); });
    await esperar(400);
    await page.mouse.move(2, 2);
    await page.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    await ctx.close();
  },
  // tour: evolução no painel (1080×1030), do título até a silhueta
  async 'painel-evolucao'({ browser, lang, alunoId }) {
    const { ctx, page } = await logar(browser, lang, { largura: 1180, altura: 900, escala: 1080 / 924 });
    await page.goto(`${BASE}/evolucao?aluno_id=${alunoId}`);
    await page.waitForSelector('#evolutionChart');
    await esperar(3000);
    await page.screenshot({ path: path.join(TMP, 'x.png'), clip: { x: 256, y: 0, width: 924, height: 881 }, animations: 'disabled' });
    await ctx.close();
  },
  // tour: financeiro do mês (1600×896)
  async 'painel-financeiro'({ browser, lang }) {
    const { ctx, page } = await logar(browser, lang, { largura: 1280, altura: 717, escala: 1.25 });
    await page.goto(`${BASE}/org_financeiro`);
    await esperar(2500);
    await page.mouse.move(2, 2);
    await page.screenshot({ path: path.join(TMP, 'x.png'), animations: 'disabled' });
    await ctx.close();
  },
};

async function og() {
  const browser = await abrirNavegador('pt');
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
  const img = 'file://' + path.join(RAIZ, 'static', 'landing', 'app-treino-andamento.webp');
  await page.goto('file://' + path.join(AQUI, 'og.html') + '?img=' + encodeURIComponent(img));
  await page.evaluate(async () => { await document.fonts.ready; await document.getElementById('app').decode(); });
  const saida = path.join(RAIZ, 'static', 'icones', 'og.jpg');
  await page.screenshot({ path: saida, type: 'jpeg', quality: 88 });
  console.log(`  ${path.relative(RAIZ, saida)}  ${(fs.statSync(saida).size / 1024).toFixed(0)} KB`);
  await browser.close();
}

(async () => {
  const args = process.argv.slice(2);
  const i = args.indexOf('--lang');
  const langs = i >= 0 ? args[i + 1].split(',') : D.IDIOMAS;
  const pedidos = args.filter(a => PRINTS[a]);
  const soOg = args.includes('og') && !pedidos.length;
  for (const lang of soOg ? [] : langs) {
    const browser = await abrirNavegador(lang);
    const { ctx, page } = await logar(browser, lang);
    const alunoId = await page.evaluate(async n => (await (await fetch('/api/org/listar_alunos')).json()).find(a => a.nome === n).id, D.ALUNOS[lang][0][0]);
    console.log('prints', lang);
    for (const nome of pedidos.length ? pedidos : Object.keys(PRINTS)) {
      const r = await PRINTS[nome]({ browser, lang, painel: page, alunoId });
      webp(path.join(TMP, 'x.png'), lang, nome);
      for (const [arq, destino] of (r && r.extra) || []) webp(path.join(TMP, arq), lang, destino);
    }
    await ctx.close();
    await browser.close();
  }
  // imagem de compartilhamento (só em português, como o site manda por padrão)
  if (langs.includes('pt') && (!pedidos.length || args.includes('og'))) await og();
})().catch(e => { console.error(e); process.exit(1); });
