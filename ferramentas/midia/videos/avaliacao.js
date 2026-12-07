// Vídeo da avaliação física (tour, "As contas da avaliação, prontas."): dobras de Pollock digitadas, o % de gordura,
// a curva de evolução da aluna e as outras calculadoras (calorias e zonas de FC).
const { focar, uniao, centro, kf } = require('./_roteiro');

const DOBRAS = ['20', '17', '27'];  // tríceps, supra-ilíaca e coxa: 25,5% com 32 anos (a última avaliação do seed)

async function capturar(k, { BASE, esperar }) {
  const { page, lang, demo } = k;
  const alunoId = await page.evaluate(async n => (await (await fetch('/api/org/listar_alunos')).json()).find(a => a.nome === n).id, demo.ALUNOS[lang][0][0]);
  await page.goto(`${BASE}/calculadoras?aluno_id=${alunoId}`);
  await esperar(1500);
  await page.fill('#bf-idade', '32');
  await page.evaluate(() => document.getElementById('bf-idade').dispatchEvent(new Event('input', { bubbles: true })));
  await page.mouse.move(5, 5);
  const jan = { pagina: false };
  const r = {};
  r.form = await k.rect('.av-form:not([hidden]), .av-card, form', jan).catch(() => null);
  r.fem = await k.rect('label:has(input[name=bf-sexo][value=F])', jan);
  r.d = [];
  for (let i = 1; i <= 3; i++) r.d.push(await k.rect('#bf-dobra' + i, jan));
  r.calc = await k.rect('.av-go >> visible=true', jan).catch(async () => k.rect('.av-go', jan));
  r.resultado = await k.rect('.av-result', jan);
  r.tabs = await k.rect('.av-tabs', jan);
  r.tabTmb = await k.rect('.av-tab[data-tab=tmb]', jan);
  r.tabZona = await k.rect('.av-tab[data-tab=zona]', jan);
  r.card = uniao(r.tabs, r.d[2], r.calc);
  await k.salvar('av_0');
  await page.click('label:has(input[name=bf-sexo][value=F])');
  await esperar(300);
  await page.mouse.move(5, 5);
  await k.salvar('av_fem');
  // dobras digitadas uma a uma
  let n = 0;
  for (let i = 0; i < 3; i++) {
    await page.click('#bf-dobra' + (i + 1));
    for (const ch of DOBRAS[i]) {
      await page.keyboard.type(ch);
      await esperar(120);
      await page.mouse.move(5, 5);
      await k.salvar('av_d' + n++);
    }
  }
  r.nd = n;
  await page.click('#tab-bf .av-go, .av-go >> visible=true');
  await esperar(1200);
  await page.mouse.move(5, 5);
  await page.evaluate(() => document.activeElement && document.activeElement.blur());
  r.resultado = await k.rect('.av-result', jan);
  r.salvar = await k.rect('.av-result button, .av-result .ed-btn', jan).catch(() => r.resultado);
  await k.salvar('av_bf');

  // outras calculadoras
  await page.click('.av-tab[data-tab=tmb]');
  await esperar(400);
  await page.fill('#t-alt', '165');  // altura vale para as outras abas também
  await page.click('label:has(input[name=t-sexo][value=F])');
  await page.click('.av-go >> visible=true');
  await esperar(1000);
  await page.mouse.move(5, 5);
  r.resTmb = await k.rect('.av-result', jan);
  await k.salvar('av_tmb');
  await page.click('.av-tab[data-tab=zona]');
  await esperar(400);
  await page.fill('#z-fc', '62');
  await page.click('.av-go >> visible=true');
  await esperar(1000);
  await page.mouse.move(5, 5);
  r.resZona = await k.rect('.av-result', jan);
  await k.salvar('av_zona');

  // evolução da aluna (página inteira, na largura normal)
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${BASE}/evolucao?aluno_id=${alunoId}`);
  await page.waitForSelector('#evolutionChart');
  await esperar(3000);
  r.kpis = await k.rect('.kpi-grid');
  r.grafico = await k.marcar('grafico', () => document.getElementById('evolutionChart').closest('.card')).then(s => k.rect(s));
  r.silhueta = await k.marcar('silhueta', () => [...document.querySelectorAll('.card')].find(c => c.querySelector('svg') && !c.querySelector('canvas') && c.getBoundingClientRect().height > 300)).then(s => k.rect(s)).catch(() => null);
  await k.salvar('ev', { cheia: true });
  return { r, alunoId };
}

function roteiro({ plates, meta, L }) {
  const { r } = meta;
  const fmt = 'h';
  const A = plates.av_0, E = plates.ev;
  const leg = L.avaliacao;
  const form = focar(fmt, A, uniao(r.d[0], r.fem, r.calc, [r.d[0][0], r.d[0][1] - 110, 10, 10]), 1.08);
  const tudo = focar(fmt, A, uniao(r.card, r.resultado), 1.04);
  const res = focar(fmt, A, r.resultado, 1.12);
  const resZ = focar(fmt, A, uniao(r.tabs, r.resZona), 1.04);
  const topoEv = focar(fmt, E, uniao(r.kpis, r.grafico), 1.04);
  const graf = focar(fmt, E, r.grafico, 1.06);
  const silh = r.silhueta ? focar(fmt, E, r.silhueta, 1.06) : graf;

  const td = i => 3.5 + i * (1.9 / r.nd);
  const tela = [
    { de: 0, ate: 3.0, plate: 'av_0', cam: [kf(0, tudo), kf(2.2, tudo), kf(3.0, form)] },
    { de: 3.0, ate: td(0), plate: 'av_fem', cam: [kf(0, form)] },
  ];
  for (let i = 0; i < r.nd; i++) tela.push({ de: td(i), ate: i === r.nd - 1 ? 5.95 : td(i + 1), plate: 'av_d' + i, cam: [kf(0, form)] });
  tela.push({ de: 5.95, ate: 8.75, plate: 'av_bf', cam: [kf(5.95, form), kf(6.7, res)] });
  tela.push({ de: 8.75, ate: 13.6, plate: 'ev', entra: 'troca', url: 'pumpo.com.br/evolucao', cam: [kf(8.75, topoEv), kf(10.3, topoEv), kf(11.2, r.silhueta ? silh : graf)] });
  tela.push({ de: 13.6, ate: 15.8, plate: 'av_tmb', entra: 'troca', cam: [kf(13.6, resZ)] });
  tela.push({ de: 15.8, ate: 22.4, plate: 'av_zona', cam: [kf(15.8, resZ)] });

  return {
    formato: fmt, dur: 22.4, poster: 7.4, url: 'pumpo.com.br/calculadoras',
    gancho: { de: 0, ate: 2.4, linhas: leg.gancho },
    tela,
    realces: [
      { de: 6.6, ate: 8.0, r: r.resultado },
      { de: 9.3, ate: 10.6, r: r.grafico },
      { de: 14.0, ate: 15.6, r: r.resTmb },
      { de: 16.1, ate: 17.8, r: r.resZona },
    ],
    cursor: [
      { de: 2.6, ate: 3.2, pos: [[2.6, ...centro(r.d[1])], [3.0, ...centro(r.fem)]], cliques: [3.0] },
      { de: 5.3, ate: 6.0, pos: [[5.3, ...centro(r.d[2])], [5.85, ...centro(r.calc)]], cliques: [5.9] },
      { de: 8.0, ate: 8.75, pos: [[8.0, ...centro(r.resultado)], [8.5, ...centro(r.salvar)]], cliques: [8.6] },
      { de: 13.6, ate: 16.0, pos: [[13.6, ...centro(r.tabTmb)], [15.2, ...centro(r.tabTmb)], [15.7, ...centro(r.tabZona)]], cliques: [13.6, 15.8] },
    ],
    legendas: [
      { de: 2.5, ate: 8.7, icone: 'ruler', ...leg.dobras },
      { de: 8.8, ate: 13.5, icone: 'chart-line-up', ...leg.evolucao },
      { de: 13.6, ate: 18.0, icone: 'calculator', ...leg.outras },
    ],
    final: { de: 18.0, ...L.final },
  };
}

module.exports = { capturar, roteiro, largura: 1180, altura: 860 };
