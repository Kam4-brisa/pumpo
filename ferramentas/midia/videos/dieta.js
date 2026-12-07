// Vídeo da dieta (tour, "Macros somados enquanto você monta."): busca na TACO digitando, medida caseira,
// aviso da anamnese e a dieta chegando no app do aluno com a lista de compras.
const { abrirApp, aba } = require('./_aluno');
const { focar, uniao, centro, kf } = require('./_roteiro');

const BUSCA = { pt: 'frango peito', en: 'chicken', es: 'pechuga', zh: '鸡胸', ja: '鶏むね', ...require('../demo_novos').BUSCA };
const FRANGO = 'Frango, peito, sem pele, grelhado';

async function capturar(k, { BASE, esperar }) {
  const { page, lang, demo } = k;
  const nomeFrango = lang === 'pt' ? FRANGO : demo.ALIMENTOS[FRANGO][lang];
  const alunoId = await page.evaluate(async n => (await (await fetch('/api/org/listar_alunos')).json()).find(a => a.nome === n).id, demo.ALUNOS[lang][0][0]);
  await page.goto(`${BASE}/app?aluno_id=${alunoId}`);
  await page.waitForFunction(() => document.querySelectorAll('.food-item').length > 8);
  await esperar(1500);

  // tira o frango do almoço (o vídeo coloca de volta) e abre uma linha nova ali
  await page.evaluate(n => {
    const almoco = document.querySelectorAll('.meal-card')[2];
    almoco.dataset.alvo = 'almoco';
    const it = [...almoco.querySelectorAll('.food-item')].find(i => i.querySelector('.food-select').value.trim() === n);
    it.remove();
    calc();
    almoco.querySelector('.ed-add').click();
  }, nomeFrango);
  await esperar(500);
  const r = {};
  // página inteira (anamnese no topo e os alimentos marcados)
  await page.evaluate(() => scrollTo(0, 0));
  await esperar(300);
  r.ana = await k.rect('.ana-aviso');
  r.flags = await page.$$eval('.food-item.ana-alto', els => els.map(e => { const b = e.getBoundingClientRect(); return [b.left, b.top + scrollY, b.width, b.height]; }));
  r.lanche = await page.$eval('.meal-card:nth-of-type(2)', e => { const b = e.getBoundingClientRect(); return [b.left, b.top + scrollY, b.width, b.height]; }).catch(() => null);
  await k.salvar('d_full', { cheia: true });

  // almoço logo abaixo do resumo (que é fixo no topo)
  await page.evaluate(() => { const a = document.querySelector('[data-alvo="almoco"]'); scrollTo(0, a.getBoundingClientRect().top + scrollY - 150); });
  await esperar(500);
  const linha = await k.marcar('linha', () => [...document.querySelectorAll('[data-alvo="almoco"] .food-item')].pop());
  await page.focus(linha + ' .food-select');
  const jan = { pagina: false };
  r.resumo = await k.rect('.dt-summary', jan);
  r.almoco = await k.rect('[data-alvo="almoco"]', jan);
  r.linha = await k.rect(linha, jan);
  r.busca = await k.rect(linha + ' .food-select', jan);
  r.total = await k.rect('.dt-summary', jan);
  await k.salvar('d_0');

  // digitando
  const q = [...BUSCA[lang]];
  for (let i = 0; i < q.length; i++) {
    await page.keyboard.type(q[i]);
    await esperar(450);
    await k.salvar('d_q' + i);
  }
  r.nq = q.length;
  r.pop = await k.rect('.bs-pop', jan);
  const item = await k.marcar('item', n => [...document.querySelectorAll('.bs-pop .bs-item')].find(e => e.textContent.trim().startsWith(n)), nomeFrango);
  r.item = await k.rect(item, jan);
  await page.click(item);
  await esperar(700);
  await page.mouse.move(5, 5);
  await k.salvar('d_sel');

  // medida caseira: abre o seletor e escolhe filé
  const btn = linha + ' .sl-btn';
  r.medida = await k.rect(btn, jan);
  await page.click(btn);
  await esperar(500);
  r.medPop = await k.rect('.sl-pop:not([hidden])', jan).catch(() => k.rect('.sl-pop', jan));
  const idx = await page.$eval(linha + ' select.food-medida', s => [...s.options].findIndex(o => o.value === 'filé'));
  const opc = `.sl-pop .bs-item[data-i="${idx}"]`;
  r.file = await k.rect(opc, jan);
  await page.mouse.move(5, 5);
  await k.salvar('d_med');
  await page.click(opc);
  await esperar(600);
  await page.mouse.move(5, 5);
  await page.evaluate(() => document.activeElement && document.activeElement.blur());
  await esperar(300);
  r.linha = await k.rect(linha, jan);
  await k.salvar('d_file');

  // app do aluno: refeições e lista de compras
  const cel = await abrirApp(k, alunoId);
  const dieta = await aba(cel, 'cel_dieta', 'dieta');
  dieta.almoco = await cel.page.evaluate(n => {
    const h = [...document.querySelectorAll('.card-header')].find(e => e.textContent.includes(n));
    return h ? h.getBoundingClientRect().top + scrollY - 70 : 900;
  }, demo.REFEICOES[2].titulo[lang]);
  const compras = await aba(cel, 'cel_compras', 'compras');
  await cel.ctx.close();
  return { r, dieta, compras, alunoId };
}

function roteiro({ plates, meta, L }) {
  const { r } = meta;
  const fmt = 'h';
  const Z = plates.d_0, F = plates.d_full;
  const leg = L.dieta;
  const geral = focar(fmt, Z, uniao(r.resumo, r.almoco), 1.02);
  // perto: a linha nova com a lista da busca / o seletor de medida (sem a coluna de macros)
  const linha = focar(fmt, Z, [r.linha[0], r.linha[1] - 30, Math.max(r.pop[0] + r.pop[2], r.medida[0] + r.medida[2]) - r.linha[0] + 30, r.pop[1] + r.pop[3] - r.linha[1] + 50], 1.04);
  const medida = focar(fmt, Z, [r.medida[0] - 330, r.linha[1] - 20, r.medida[2] + 420, r.medPop[1] + r.medPop[3] - r.linha[1] + 50], 1.04);
  const ana = focar(fmt, F, [r.ana[0], r.ana[1] - 10, Math.min(r.ana[2], 620), r.ana[3] + 20], 1.1);
  const temFlag = r.flags && r.flags.length;
  const flag = temFlag ? focar(fmt, F, [r.flags[0][0], r.flags[0][1] - 90, r.flags[0][2], r.flags[0][3] + 150], 1.02) : ana;

  // digitação: um print por letra
  const tq = i => 3.2 + i * (1.3 / r.nq);
  const tela = [{ de: 0, ate: tq(0), plate: 'd_0', cam: [kf(0, geral), kf(2.2, geral), kf(3.1, linha)] }];
  for (let i = 0; i < r.nq; i++) tela.push({ de: tq(i), ate: i === r.nq - 1 ? 5.3 : tq(i + 1), plate: 'd_q' + i, cam: [kf(0, linha)] });
  tela.push({ de: 5.3, ate: 9.0, plate: 'd_sel', cam: [kf(5.3, linha), kf(6.4, geral), kf(8.2, geral), kf(9.0, medida)] });
  tela.push({ de: 9.0, ate: 10.9, plate: 'd_med', cam: [kf(9.0, medida)] });
  tela.push({ de: 10.9, ate: 12.1, plate: 'd_file', cam: [kf(10.9, medida), kf(12.1, geral)] });
  tela.push({ de: 12.1, ate: 24, plate: 'd_full', entra: 'troca', cam: temFlag ? [kf(12.1, ana), kf(13.6, ana), kf(14.5, flag)] : [kf(12.1, ana)] });

  return {
    formato: fmt, dur: 24, poster: 7.6, url: 'pumpo.com.br/app',
    gancho: { de: 0, ate: 2.4, linhas: leg.gancho },
    tela,
    realces: [
      { de: 6.3, ate: 8.3, r: r.resumo },
      { de: 9.3, ate: 10.8, r: r.medPop },
      { de: 12.5, ate: 14.3, r: r.ana },
      ...(temFlag ? [{ de: 14.7, ate: 15.8, r: r.flags[0] }] : []),
    ],
    cursor: [
      { de: 2.6, ate: 3.2, pos: [[2.6, ...centro(r.almoco)], [3.1, ...centro(r.busca)]], cliques: [3.1] },
      { de: 4.6, ate: 5.35, pos: [[4.6, r.busca[0] + 40, r.busca[1] + 20], [5.1, ...centro(r.item)]], cliques: [5.2] },
      { de: 8.4, ate: 12.0, pos: [[8.4, ...centro(r.linha)], [9.0, ...centro(r.medida)], [9.9, ...centro(r.medida)], [10.6, ...centro(r.file)], [11.6, ...centro(r.file)]], cliques: [9.05, 10.8] },
    ],
    legendas: [
      { de: 2.5, ate: 8.4, icone: 'bowl-food', ...leg.busca },
      { de: 8.5, ate: 12.0, icone: 'spoon', ...leg.medidas },
      { de: 12.1, ate: 15.9, icone: 'first-aid-kit', ...leg.anamnese },
      { de: 16.0, ate: 20.2, icone: 'device-mobile', ...leg.app },
    ],
    escurecer: [{ de: 16.0, ate: 20.2 }],
    celular: [{ de: 16.1, ate: 20.2, pos: [1080, 110, 1.0], telas: [[16.1, 'cel_dieta', 0, ['cel_dieta_topo', 'cel_dieta_nav']], [18.3, 'cel_compras', 0, ['cel_compras_topo', 'cel_compras_nav']]],
      rolagem: [[16.6, 0], [17.9, meta.dieta.almoco], [18.29, meta.dieta.almoco], [18.3, 0], [18.9, 0], [20.0, 260]] }],
    final: { de: 20.2, ...L.final },
  };
}

// janela mais estreita: as linhas do editor ficam menores e a câmera chega mais perto
module.exports = { capturar, roteiro, largura: 1180, altura: 860 };
