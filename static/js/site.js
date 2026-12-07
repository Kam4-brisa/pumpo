// Pumpo: comportamento das páginas públicas (landing e tour)
document.documentElement.classList.remove('no-js');

// Borda da navegação depois que o topo sai da tela
(function () {
  const nav = document.querySelector('.nav');
  const topo = document.getElementById('topo');
  if (!nav || !topo || !('IntersectionObserver' in window)) return;
  new IntersectionObserver(([e]) => nav.classList.toggle('scrolled', !e.isIntersecting)).observe(topo);
})();

// Revelação dos blocos ao entrar na tela
(function () {
  const els = document.querySelectorAll('.rv');
  if (!('IntersectionObserver' in window)) { els.forEach(el => el.classList.add('in')); return; }
  const io = new IntersectionObserver(entries => {
    entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
  els.forEach(el => io.observe(el));
})();

// Tour: marca o capítulo visível no índice lateral e nos chips do celular
(function () {
  const caps = document.querySelectorAll('.chap[id]');
  if (!caps.length || !('IntersectionObserver' in window)) return;
  const links = document.querySelectorAll('.t-index a, .t-chips a');
  const marcar = id => links.forEach(a => {
    const on = a.getAttribute('href') === '#' + id;
    a.classList.toggle('on', on);
    if (on && a.closest('.t-chips')) a.scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'smooth' });
  });
  const io = new IntersectionObserver(entries => {
    entries.forEach(e => { if (e.isIntersecting) marcar(e.target.id); });
  }, { rootMargin: '-45% 0px -50% 0px' });
  caps.forEach(c => io.observe(c));
  const topo = document.getElementById('topo');
  if (topo) new IntersectionObserver(([e]) => { if (e.isIntersecting) marcar(caps[0].id); }).observe(topo);
})();

// Tour: abas Profissional / Aluno (link direto com /tour#aluno)
(function () {
  const abas = [...document.querySelectorAll('.t-tabs [role="tab"]')];
  if (!abas.length) return;
  const abrir = (aba, foco) => {
    abas.forEach(a => {
      const on = a === aba;
      a.setAttribute('aria-selected', on);
      a.tabIndex = on ? 0 : -1;
      const painel = document.getElementById(a.getAttribute('aria-controls'));
      painel.hidden = !on;
      if (on) painel.querySelectorAll('.rv').forEach(el => el.classList.add('in'));
    });
    if (foco) aba.focus();
    history.replaceState(null, '', aba.id === 'tab-aluno' ? '#aluno' : location.pathname);
  };
  abas.forEach((a, i) => {
    a.addEventListener('click', () => abrir(a));
    a.addEventListener('keydown', e => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      abrir(abas[(i + (e.key === 'ArrowRight' ? 1 : abas.length - 1)) % abas.length], true);
    });
  });
  if (location.hash === '#aluno') abrir(document.getElementById('tab-aluno'));
})();

// ---------- Animações da landing ----------
// Todas respeitam "reduzir movimento" do sistema e só rodam onde fazem sentido.
const semMovimento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const ponteiroFino = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

// Título do hero: entra palavra por palavra (dá ritmo à primeira leitura). Espera a tradução, senão quebra o texto em português
((window.I18N && window.I18N.pronto) || Promise.resolve()).then(function () {
  const h1 = document.querySelector('.hero h1');
  if (!h1 || semMovimento) return;
  const texto = h1.textContent.trim();
  // japonês e chinês não têm espaço entre palavras: o Segmenter acha as palavras (senão vira um bloco só que não quebra linha)
  let palavras = texto.split(/(?<=\s)/);
  if (window.Intl && Intl.Segmenter) {
    palavras = [];
    for (const s of new Intl.Segmenter(document.documentElement.lang, { granularity: 'word' }).segment(texto)) {
      if ((!s.isWordLike || /^\s+$/.test(s.segment)) && palavras.length) palavras[palavras.length - 1] += s.segment;
      else palavras.push(s.segment);
    }
  }
  h1.setAttribute('aria-label', texto);
  h1.innerHTML = palavras.map((p, i) => `<span class="split-w" aria-hidden="true" style="--w:${i}">${p}</span>`).join('');
  h1.classList.remove('rv');
  h1.classList.add('js-split');
});

// Números: contam do zero até o valor quando aparecem na tela
(function () {
  const nums = document.querySelectorAll('.stats-line .n');
  if (!nums.length || semMovimento || !('IntersectionObserver' in window)) return;
  const fmt = n => Math.round(n).toLocaleString('pt-BR');
  const contar = el => {
    const alvo = parseInt(el.textContent.replace(/\D/g, ''), 10);
    if (!alvo) return;
    const dur = 1400, t0 = performance.now();
    const passo = t => {
      const k = Math.min(1, (t - t0) / dur);
      el.textContent = fmt(alvo * (1 - Math.pow(2, -10 * k)));  // desacelera no fim
      if (k < 1) requestAnimationFrame(passo); else el.textContent = fmt(alvo);
    };
    requestAnimationFrame(passo);
  };
  nums.forEach(el => { el.style.minWidth = el.offsetWidth + 'px'; });  // evita a linha pular enquanto conta
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) { contar(e.target); io.unobserve(e.target); }
  }), { threshold: 0.6 });
  nums.forEach(el => io.observe(el));
})();

// Hero: celulares inclinam levemente seguindo o ponteiro (profundidade do produto)
(function () {
  const area = document.querySelector('.hero');
  const vis = document.querySelector('.hero-visual');
  if (!area || !vis || semMovimento || !ponteiroFino) return;
  let alvoX = 0, alvoY = 0, x = 0, y = 0, rodando = false;
  const loop = () => {
    x += (alvoX - x) * 0.08; y += (alvoY - y) * 0.08;
    vis.style.setProperty('--rx', (x * 6).toFixed(2) + 'deg');
    vis.style.setProperty('--ry', (-y * 4).toFixed(2) + 'deg');
    vis.style.setProperty('--px', x.toFixed(3));
    vis.style.setProperty('--py', y.toFixed(3));
    if (Math.abs(alvoX - x) > 0.001 || Math.abs(alvoY - y) > 0.001) requestAnimationFrame(loop); else rodando = false;
  };
  const mover = (nx, ny) => { alvoX = nx; alvoY = ny; if (!rodando) { rodando = true; requestAnimationFrame(loop); } };
  area.addEventListener('pointermove', e => {
    const r = vis.getBoundingClientRect();
    mover(Math.max(-1, Math.min(1, (e.clientX - (r.left + r.width / 2)) / (r.width))),
          Math.max(-1, Math.min(1, (e.clientY - (r.top + r.height / 2)) / (r.height))));
  });
  area.addEventListener('pointerleave', () => mover(0, 0));
})();

// Botão principal do hero: puxa levemente em direção ao cursor
(function () {
  const btn = document.querySelector('.hero-ctas .btn-primary');
  if (!btn || semMovimento || !ponteiroFino) return;
  btn.addEventListener('pointermove', e => {
    const r = btn.getBoundingClientRect();
    btn.style.setProperty('--bx', ((e.clientX - r.left - r.width / 2) * 0.25).toFixed(1) + 'px');
    btn.style.setProperty('--by', ((e.clientY - r.top - r.height / 2) * 0.35).toFixed(1) + 'px');
  });
  btn.addEventListener('pointerleave', () => { btn.style.setProperty('--bx', '0px'); btn.style.setProperty('--by', '0px'); });
})();

// "Três passos": a linha liga os passos em sequência quando a seção aparece
(function () {
  const flow = document.querySelector('.flow');
  if (!flow) return;
  if (semMovimento || !('IntersectionObserver' in window)) { flow.classList.add('drawn'); return; }
  const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { flow.classList.add('drawn'); io.disconnect(); } }, { threshold: 0.45 });
  io.observe(flow);
})();

// Planos: brilho acompanha o cursor dentro do card
(function () {
  if (semMovimento || !ponteiroFino) return;
  document.querySelectorAll('.plan').forEach(card => card.addEventListener('pointermove', e => {
    const r = card.getBoundingClientRect();
    card.style.setProperty('--mx', (e.clientX - r.left) + 'px');
    card.style.setProperty('--my', (e.clientY - r.top) + 'px');
  }));
})();

// Vídeos: só carregam e tocam quando aparecem na tela; com "reduzir movimento" fica o poster
(() => {
  const vids = document.querySelectorAll('.vid video');
  if (!vids.length || semMovimento || !('IntersectionObserver' in window)) return;
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) e.target.play().catch(() => {});
    else e.target.pause();
  }), { threshold: 0.35 });
  vids.forEach(v => io.observe(v));
})();
