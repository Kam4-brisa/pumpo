// Vídeo do painel (landing, seção "Um painel para toda a sua carteira"): quem precisa de atenção, o card do aluno
// e o "Enviar app" chegando no celular do aluno. O painel-vertical usa os mesmos prints.
const { abrirApp, aba } = require('./_aluno');
const { focar, uniao, centro, kf } = require('./_roteiro');
const { MSG_ACESSO } = require('../demo_novos');

const MSG = {
  pt: (n, link, cod) => `Oi, ${n}! Seu treino e sua dieta já estão no app.\n\nToque para entrar: ${link}\n\nSe pedir, seu código de acesso é ${cod}`,
  en: (n, link, cod) => `Hi ${n}! Your workouts and diet are ready in the app.\n\nTap to sign in: ${link}\n\nIf asked, your access code is ${cod}`,
  es: (n, link, cod) => `¡Hola, ${n}! Tu entreno y tu dieta ya están en la app.\n\nToca para entrar: ${link}\n\nSi te lo pide, tu código de acceso es ${cod}`,
  zh: (n, link, cod) => `${n}，你好！你的训练和饮食计划已经在 App 里了。\n\n点击进入：${link}\n\n如需输入，访问码是 ${cod}`,
  ja: (n, link, cod) => `${n}さん、こんにちは！トレーニングと食事プランがアプリに届きました。\n\nタップしてログイン：${link}\n\n求められたら、アクセスコードは ${cod} です`,
  ...MSG_ACESSO,
};

async function capturar(k, { BASE, esperar }) {
  const { page, lang, demo } = k;
  const [nome] = demo.ALUNOS[lang][0];
  await page.goto(BASE + '/org_panel');
  await page.waitForSelector('.student-card');
  await page.waitForSelector('.at-card');
  await esperar(1800);
  const card = await k.marcar('card', n => [...document.querySelectorAll('.student-card')].find(c => c.querySelector('.sc-name').textContent.trim() === n), nome);
  const alunoId = await page.$eval(card, el => el.dataset.id);
  await page.evaluate(() => scrollTo(0, 0));
  const r = {
    kpis: uniao(...await page.$$eval('.kpi-card', els => els.map(e => { const b = e.getBoundingClientRect(); return [b.left, b.top + scrollY, b.width, b.height]; }))),
    atencao: await k.rect('#box-atencao'),
    parado: await k.rect('.at-card.parado'),
    dor: await k.rect('.at-card.dor'),
    carga: await k.rect('.at-card.carga'),
    mensal: await k.marcar('mensal', () => [...document.querySelectorAll('.at-card')].find(c => c.querySelector('.fa-hand-holding-dollar'))).then(s => k.rect(s)),
    card: await k.rect(card),
    pulso: await k.rect(card + ' .sc-pulse'),
    enviar: await k.rect(card + ' .sc-send'),
  };
  await k.salvar('painel', { cheia: true });

  // Enviar app -> modal de acesso
  await page.$eval(card + ' .sc-send', b => { b.scrollIntoView({ block: 'center' }); });
  await esperar(400);
  const noJanela = await k.rect(card + ' .sc-send', { pagina: false });
  await page.click(card + ' .sc-send');
  await page.waitForSelector('#modal-acesso', { state: 'visible' });
  await esperar(900);
  r.modal = await k.rect('#modal-acesso .modal, #modal-acesso > div', { pagina: false });
  r.enviarMsg = await k.marcar('enviar-msg', () => [...document.querySelectorAll('#modal-acesso button')].find(b => /enviarMensagemAcesso/.test(b.getAttribute('onclick') || '')))
    .then(sel => k.rect(sel, { pagina: false }));
  r.enviarNaJanela = noJanela;
  const acesso = await page.evaluate(() => ({ codigo: acessoAtual.codigo, link: acessoAtual.link }));
  await k.salvar('acesso');

  // app do aluno recebendo a dieta
  const cel = await abrirApp(k, alunoId);
  cel.k.lang = lang;
  const dieta = await aba(cel, 'cel_dieta', 'dieta');
  await cel.ctx.close();

  const primeiro = nome.split(/\s+/)[0];
  const link = 'pumpo.com.br/entrar?c=' + acesso.codigo.replace(/-/g, '');
  return { r, nome, primeiro, codigo: acesso.codigo, msg: MSG[lang](lang === 'ja' || lang === 'zh' ? nome : primeiro, link, acesso.codigo), link, dieta };
}

const esc = s => String(s).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));

function roteiro({ plates, meta, L }, fmt = 'h') {
  const { r } = meta;
  const P = plates.painel, A = plates.acesso;
  const V = fmt === 'v';
  const leg = L.painel;
  const topo = focar(fmt, P, uniao(r.kpis, r.atencao), 1.06);
  // parados e dor de perto (cada metade do quadro "Precisa de atenção"), para dar para ler
  const aten = V ? focar(fmt, P, r.parado, 1.25) : focar(fmt, P, uniao(r.parado, r.mensal), 1.1);
  const dor = V ? focar(fmt, P, r.dor, 1.25) : focar(fmt, P, uniao(r.dor, r.carga), 1.1);
  const card = focar(fmt, P, r.card, V ? 1.12 : 1.5);
  const pulso = focar(fmt, P, uniao(r.pulso, r.card), V ? 1.1 : 1.35);
  const modal = focar(fmt, A, r.modal, V ? 1.04 : 1.12);
  const msgHtml = esc(meta.msg).replace(esc(meta.link), `<span class="link">${esc(meta.link)}</span>`).replace(meta.codigo, `<b>${meta.codigo}</b>`);

  return {
    formato: fmt, dur: 22, poster: 10.6, url: 'pumpo.com.br/org_panel',
    gancho: { de: 0, ate: 2.6, linhas: leg.gancho },
    tela: [
      { de: 0, ate: 13.35, plate: 'painel', cam: V
        ? [kf(0, topo), kf(2.3, topo), kf(3.3, aten), kf(5.4, aten), kf(6.2, dor), kf(7.9, dor), kf(9.0, card), kf(10.4, pulso), kf(12.4, pulso), kf(13.3, card)]
        : [kf(0, topo), kf(2.3, topo), kf(3.3, aten), kf(5.4, aten), kf(6.2, dor), kf(7.9, dor), kf(9.0, card), kf(10.4, pulso), kf(12.4, pulso), kf(13.3, card)] },
      { de: 13.35, ate: 22, plate: 'acesso', entra: 'troca', cam: [kf(13.35, [modal[0], modal[1], modal[2] * .97]), kf(15.2, modal)] },
    ],
    realces: [
      { de: 3.6, ate: 5.6, r: r.parado },
      { de: 6.3, ate: 7.95, r: r.dor },
      { de: 10.2, ate: 12.3, r: r.pulso },
    ],
    cursor: [
      { de: 11.9, ate: 13.35, pos: [[11.9, ...centro(r.pulso)], [12.8, ...centro(r.enviar)]], cliques: [13.05] },
      { de: 13.45, ate: 15.1, pos: [[13.45, ...centro(r.modal)], [14.3, ...centro(r.enviarMsg)]], cliques: [14.55] },
    ],
    legendas: [
      { de: 2.7, ate: 8.1, icone: 'bell-ringing', ...leg.atencao },
      { de: 8.2, ate: 12.8, icone: 'chart-line-up', ...leg.card },
      { de: 12.9, ate: 17.6, icone: 'paper-plane-tilt', ...leg.enviar },
    ],
    escurecer: [{ de: 14.8, ate: 17.6 }],
    bolhas: [{ de: 14.9, ate: 17.6, titulo: meta.nome, html: msgHtml, hora: '15:41', pos: V ? [60, 1150] : [800, 470] }],
    celular: [{ de: 15.3, ate: 17.6, pos: V ? [520, 780, 1.1] : [1420, 150, .98], telas: [[15.3, meta.dieta.nome, 0]],
      fixos: [meta.dieta.topo, meta.dieta.nav], rolagem: [[15.9, 0], [17.4, Math.min(520, meta.dieta.altura - 800)]] }],
    final: { de: 17.6, ...L.final },
  };
}

module.exports = { capturar, roteiro: a => roteiro(a, 'h'), roteiroFmt: roteiro };
