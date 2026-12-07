// Prints do app do aluno (celular 390×844, 2x) para os vídeos: o conteúdo da aba em página inteira, sem o topo e o
// menu inferior, que vão em prints separados e ficam presos no celular do palco enquanto o conteúdo rola.
const { BASE, esperar } = require('../comum');

// Hora fixa de tarde (a saudação fica "Boa tarde") e água já bebida no dia
function horaDemo() {
  const d = new Date();
  d.setHours(15, 40, 0, 0);
  return d;
}

async function abrirApp(k, alunoId, { agua = 1750 } = {}) {
  const tok = await k.page.evaluate(async id => {
    const r = await fetch(`/api/org/link_aluno/${id}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    return (await r.json()).link.split('/aluno/')[1];
  }, alunoId);
  const cel = await k.celular();
  const hora = horaDemo();
  await cel.page.clock.setFixedTime(hora);
  const chave = 'pumpo_water_' + hora.toISOString().split('T')[0];
  await cel.ctx.addInitScript(([c, v]) => { try { localStorage.setItem(c, String(v)); sessionStorage.removeItem('aba-aluno'); } catch (e) {} }, [chave, agua]);
  await cel.page.goto(`${BASE}/aluno/${tok}`);
  await cel.page.waitForSelector('.bottom-nav');
  await esperar(2500);
  return { ...cel, token: tok };
}

// Salva topo, menu e o conteúdo inteiro da aba. Devolve os nomes dos prints.
async function aba(cel, nome, abaId, { antes } = {}) {
  const p = cel.page;
  await p.evaluate(id => { const b = document.querySelector(`.tab-btn[data-tab="${id}"]`); if (b) b.click(); scrollTo(0, 0); }, abaId);
  await esperar(1400);
  if (antes) await antes(p);
  await p.evaluate(() => scrollTo(0, 0));
  // topo e menu separados
  const topo = await p.$('header');
  const nav = await p.$('.bottom-nav');
  await topo.screenshot({ path: cel.k.caminho(nome + '_topo'), animations: 'disabled' });
  await nav.screenshot({ path: cel.k.caminho(nome + '_nav'), animations: 'disabled' });
  const hTopo = await topo.evaluate(e => e.getBoundingClientRect().height);
  const hNav = await nav.evaluate(e => e.getBoundingClientRect().height);
  cel.k.registrar(nome + '_topo', 390, hTopo, true);
  cel.k.registrar(nome + '_nav', 390, hNav, true);
  // conteúdo sem os fixos (e sem os botões flutuantes, que cobririam o texto no print)
  await p.addStyleTag({ content: 'header{visibility:hidden!important} .bottom-nav,.fab-container,[class*="fab"]{display:none!important}' });
  await esperar(200);
  const info = await cel.k.salvar(nome, { cheia: true, cel: true });
  await p.evaluate(() => document.querySelectorAll('style').forEach(s => { if (s.textContent.startsWith('header{visibility:hidden')) s.remove(); }));
  return { nome, topo: nome + '_topo', nav: nome + '_nav', altura: info.h, hTopo, hNav };
}

module.exports = { abrirApp, aba, horaDemo };
