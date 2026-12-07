// Vídeo da IA (tour, "A IA faz o rascunho, você decide."): "Gerar com IA" com os campos vindos da anamnese, o rascunho
// aparecendo ao vivo, o ajuste e o envio, e o Nutri Virtual respondendo o aluno no celular.
// Sem chave de IA na gravação: a resposta de exemplo passa pelo mesmo caminho da tela (NDJSON ao vivo e o chat).
const { abrirApp } = require('./_aluno');
const { focar, uniao, centro, kf } = require('./_roteiro');

async function capturar(k, { BASE, esperar }) {
  const { page, lang, demo } = k;
  const L = require('../legendas')(lang);
  const alunoId = await page.evaluate(async n => (await (await fetch('/api/org/listar_alunos')).json()).find(a => a.nome === n).id, demo.ALUNOS[lang][0][0]);
  await page.goto(`${BASE}/treino?aluno_id=${alunoId}`);
  await page.waitForSelector('.workout-card');
  await esperar(1500);
  // rascunho da IA controlado daqui: o fetch da rota devolve um stream em que empurramos cada evento
  await page.evaluate(() => {
    const orig = window.fetch;
    window.fetch = (u, o) => {
      if (String(u).includes('/api/ia/treino/rascunho')) {
        const stream = new ReadableStream({ start(c) { window.__ia = c; } });
        return Promise.resolve(new Response(stream, { headers: { 'content-type': 'application/x-ndjson' } }));
      }
      return orig(u, o);
    };
    // começa com a ficha vazia (aluna nova), sem o aviso de substituir a ficha
    document.querySelectorAll('.workout-card').forEach(e => e.remove());
    scrollTo(0, 0);
  });
  await esperar(300);
  const jan = { pagina: false };
  const r = {};
  r.gerar = await k.rect('button[onclick="abrirIATreino()"]', jan);
  r.topo = await k.rect('.ed-toolbar, .ed-head, header, h1', jan).catch(() => [0, 0, 1180, 200]);
  await k.salvar('ia_0');

  await page.click('button[onclick="abrirIATreino()"]');
  await esperar(700);
  await page.mouse.move(5, 5);
  r.modal = await k.marcar('modal', () => { const m = document.getElementById('modal-ia-treino'); return [...m.children].find(c => c.getBoundingClientRect().width > 200) || m; }).then(s => k.rect(s, jan));
  r.nota = await k.rect('#iat-ana', jan);
  r.restr = await k.rect('#iat-restr', jan);
  r.btn = await k.rect('#iat-btn', jan);
  await k.salvar('ia_modal');

  // gera: cada evento do stream vira um print
  await page.click('#iat-btn');
  await page.waitForFunction(() => window.__ia && document.querySelector('.ia-vivo'));
  await esperar(250);
  await page.mouse.move(5, 5);
  let n = 0;
  await k.salvar('ia_v' + n++);
  const manda = ev => page.evaluate(e => window.__ia.enqueue(new TextEncoder().encode(JSON.stringify(e) + '\n')), ev);
  await manda({ t: 'pensando' });
  await esperar(200);
  await k.salvar('ia_v' + n++);
  const R = demo.RASCUNHO[lang];
  for (const b of R.ficha) {
    await manda({ t: 'grupo', nome: b.titulo });
    await manda({ t: 'foco', nome: b.foco });
    await esperar(150);
    await k.salvar('ia_v' + n++);
    for (const e of b.exercicios) {
      await manda({ t: 'item', nome: e[0] });
      await esperar(130);
      await k.salvar('ia_v' + n++);
    }
  }
  r.nv = n;
  r.vivo = await k.rect('.ia-vivo', jan);
  r.modalFim = await k.rect('[data-alvo="modal"]', jan);
  const ficha = R.ficha.map(b => ({ titulo: b.titulo, foco: b.foco, exercicios: b.exercicios.map(([nome, series, reps, rest]) => ({
    nome, series: String(series), reps: String(reps), rest, tech: '', tipo: series === 1 ? 'cardio' : 'forca', video: '' })) }));
  await manda({ t: 'fim', ficha, observacoes: R.obs });
  await page.evaluate(() => window.__ia.close());
  await esperar(1200);
  await page.evaluate(() => scrollTo(0, 0));
  await page.mouse.move(5, 5);
  await esperar(300);
  r.card = await k.rect('.workout-card', jan);
  r.reps = await k.rect('.workout-card .exercise-item .ex-reps', jan);
  r.salvar = await k.rect('#btn-salvar', jan);
  await k.salvar('ia_pronto');

  // ajuste: troca as repetições do primeiro exercício e envia
  await page.click('.workout-card .exercise-item .ex-reps', { clickCount: 3 });
  await esperar(200);
  await page.mouse.move(5, 5);
  await k.salvar('ia_aj0');
  await page.keyboard.type('6-8');
  await esperar(250);
  await k.salvar('ia_aj1');
  await page.click('#btn-salvar');
  await esperar(1100);
  await page.mouse.move(5, 5);
  r.toast = await k.rect('.app-toast:last-child', jan).catch(() => null);
  await k.salvar('ia_salvo');

  // Nutri Virtual no celular do aluno
  const cel = await abrirApp(k, alunoId);
  await cel.page.route(/\/api\/public\/ia\/consultar/, async route => {
    await esperar(1800);
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ resposta: L.ia.resposta }) });
  });
  // altura da tela do celular do palco (abaixo da barra de status), para o campo de mensagem não ficar cortado
  await cel.page.setViewportSize({ width: 390, height: 825 });
  await esperar(300);
  await cel.page.click('.fab-container.right .fab-btn');
  await esperar(700);
  await cel.k.salvar('chat0', { cel: true });
  await cel.page.fill('#modal-ai-aluno input, #modal-ai-aluno textarea', demo.TEXTOS[lang].feedback[2]);
  await esperar(200);
  await cel.k.salvar('chat1', { cel: true });
  await cel.page.click('#btn-enviar-ia');
  await esperar(500);
  await cel.k.salvar('chat2', { cel: true });
  await esperar(2200);
  await cel.page.evaluate(() => document.activeElement && document.activeElement.blur());
  await esperar(300);
  await cel.k.salvar('chat3', { cel: true });
  await cel.ctx.close();
  return { r, alunoId };
}

function roteiro({ plates, meta, L }) {
  const { r } = meta;
  const fmt = 'h';
  const Z = plates.ia_0;
  const leg = L.ia;
  const topo = focar(fmt, Z, [0, 0, Z.w, 520], 1.0);
  const gerar = focar(fmt, Z, [r.gerar[0] - 420, r.gerar[1] - 120, 720, 380], 1.02);
  const modal = focar(fmt, Z, r.modal, 1.06);
  // do botão "Gerar rascunho" até o fim da lista ao vivo
  const vivo = focar(fmt, Z, [r.modalFim[0], r.btn[1] - 30, r.modalFim[2], r.vivo[1] + r.vivo[3] - r.btn[1] + 50], 1.02);
  const card = focar(fmt, Z, [r.card[0], r.card[1] - 20, r.card[2], Math.min(r.card[3], 520)], 1.04);
  const aj = focar(fmt, Z, [r.reps[0] - 520, r.reps[1] - 160, 760, 360], 1.02);
  const topoSalvar = focar(fmt, Z, r.toast ? uniao([r.salvar[0] - 420, 0, r.salvar[2] + 420, r.salvar[1] + 140], r.toast) : [r.salvar[0] - 620, 0, r.salvar[2] + 660, Math.max(r.salvar[1] + 120, 380)], 1.04);

  const tv = i => 7.3 + i * (4.5 / r.nv);
  const tela = [
    { de: 0, ate: 3.0, plate: 'ia_0', cam: [kf(0, topo), kf(2.2, topo), kf(2.9, gerar)] },
    { de: 3.0, ate: tv(0), plate: 'ia_modal', entra: 'troca', cam: [kf(3.0, modal)] },
  ];
  for (let i = 0; i < r.nv; i++) tela.push({ de: tv(i), ate: i === r.nv - 1 ? 12.0 : tv(i + 1), plate: 'ia_v' + i, cam: [kf(tv(0), modal), kf(tv(0) + .8, vivo)] });
  tela.push({ de: 12.0, ate: 14.2, plate: 'ia_pronto', entra: 'troca', cam: [kf(12.0, card), kf(13.4, card), kf(14.2, aj)] });
  tela.push({ de: 14.2, ate: 14.8, plate: 'ia_aj0', cam: [kf(0, aj)] });
  tela.push({ de: 14.8, ate: 16.45, plate: 'ia_aj1', cam: [kf(14.8, aj), kf(15.6, aj), kf(16.3, topoSalvar)] });
  tela.push({ de: 16.45, ate: 25, plate: 'ia_salvo', cam: [kf(16.45, topoSalvar)] });

  return {
    formato: fmt, dur: 25.4, poster: 11.6, url: 'pumpo.com.br/treino',
    gancho: { de: 0, ate: 2.4, linhas: leg.gancho },
    tela,
    realces: [
      { de: 4.0, ate: 6.8, r: uniao(r.restr, r.nota) },
      { de: 12.3, ate: 13.6, r: [r.card[0], r.card[1], r.card[2], Math.min(r.card[3], 480)] },
    ],
    cursor: [
      { de: 2.5, ate: 3.0, pos: [[2.5, r.gerar[0] - 200, r.gerar[1] + 120], [2.85, ...centro(r.gerar)]], cliques: [2.9] },
      { de: 6.3, ate: 7.4, pos: [[6.3, ...centro(r.restr)], [7.0, ...centro(r.btn)]], cliques: [7.15] },
      { de: 13.7, ate: 17.2, pos: [[13.7, r.reps[0] - 200, r.reps[1] + 90], [14.1, ...centro(r.reps)], [15.6, ...centro(r.reps)], [16.3, ...centro(r.salvar)], [16.9, ...centro(r.salvar)]], cliques: [14.15, 16.4] },
    ],
    legendas: [
      { de: 2.5, ate: 7.2, icone: 'sparkle', ...leg.modal },
      { de: 7.3, ate: 11.9, icone: 'lightning', ...leg.vivo },
      { de: 12.0, ate: 17.2, icone: 'check-circle', ...leg.revisao },
      { de: 17.3, ate: 21.4, icone: 'chat-circle-dots', ...leg.chat },
    ],
    escurecer: [{ de: 17.3, ate: 21.4 }],
    celular: [{ de: 17.4, ate: 21.4, pos: [1210, 110, 1.0], telas: [[17.4, 'chat1'], [18.2, 'chat2'], [19.3, 'chat3']] }],
    final: { de: 21.4, ...L.final },
  };
}

module.exports = { capturar, roteiro, largura: 1180, altura: 860 };
