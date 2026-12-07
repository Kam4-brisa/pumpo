// Tradução das telas: o texto em português do HTML e do JS é a chave; static/i18n/<idioma>.json tem a tradução.
// Carregar no <head>, antes dos outros scripts. Gerar as chaves com ferramentas/extrair_textos.py.
(function () {
  // A mesma lista do traducao.py (servidor). intl: formato de número com algarismos 0-9, igual ao das páginas do servidor
  const IDIOMAS = {
    pt: { nome: 'Português', locale: 'pt-BR' },
    en: { nome: 'English', locale: 'en-US' },
    es: { nome: 'Español', locale: 'es-ES' },
    zh: { nome: '中文', locale: 'zh-CN' },
    hi: { nome: 'हिन्दी', locale: 'hi-IN' },
    ar: { nome: 'العربية', locale: 'ar', intl: 'ar-u-nu-latn', dir: 'rtl' },
    fr: { nome: 'Français', locale: 'fr-FR' },
    bn: { nome: 'বাংলা', locale: 'bn-BD', intl: 'bn-BD-u-nu-latn' },
    ru: { nome: 'Русский', locale: 'ru-RU' },
    id: { nome: 'Bahasa Indonesia', locale: 'id-ID' },
    de: { nome: 'Deutsch', locale: 'de-DE' },
    ja: { nome: '日本語', locale: 'ja-JP' },
  };
  // Prints e vídeos: cada idioma tem os seus (static/landing/<idioma>/, static/video/<idioma>/)
  const IDIOMAS_MIDIA = Object.keys(IDIOMAS);
  // Páginas públicas com endereço por idioma (/en/, /en/tour...), traduzidas no servidor. Mesma lista do traducao.py
  const PAGINAS = ['/', '/tour', '/cadastro', '/comparar', '/app-para-personal-trainer', '/app-para-nutricionista',
    '/calculadora/gasto-calorico', '/calculadora/gordura-corporal', '/guias/como-montar-plano-alimentar', '/guias/ficha-de-treino-abc'];
  const servidor = IDIOMAS[document.documentElement.dataset.i18nServidor] ? document.documentElement.dataset.i18nServidor : '';
  const caminho = (servidor ? location.pathname.slice(servidor.length + 1) : location.pathname) || '/';
  const traduzivel = PAGINAS.includes(caminho) || caminho.startsWith('/comparar/');
  const urlNoIdioma = k => (k === 'pt' ? caminho : '/' + k + caminho) + location.search.replace(/[?&]lang=[^&]*/, '').replace(/^&/, '?') + location.hash;
  const robo = /bot|crawl|spider|slurp|lighthouse|headless/i.test(navigator.userAgent);
  const ATTRS = ['placeholder', 'title', 'aria-label', 'alt', 'data-tip'];
  const PULAR = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEXTAREA', 'CODE', 'PRE']);

  function escolherIdioma() {
    if (servidor) {
      try { localStorage.setItem('pumpo-lang', servidor); } catch (e) {}
      return servidor;
    }
    try {
      const url = new URLSearchParams(location.search).get('lang');
      if (url && IDIOMAS[url]) { localStorage.setItem('pumpo-lang', url); return url; }
      const salvo = localStorage.getItem('pumpo-lang');
      if (salvo && IDIOMAS[salvo]) return salvo;
    } catch (e) {}
    const nav = (navigator.language || 'pt').slice(0, 2).toLowerCase();
    return IDIOMAS[nav] ? nav : 'pt';
  }

  let lang = escolherIdioma();
  if (traduzivel && !servidor && lang !== 'pt') {
    // página pública em português: quem escolheu outro idioma vai para o endereço dele; robô fica no português
    if (robo) lang = 'pt';
    else {
      document.documentElement.style.visibility = 'hidden';
      location.replace(urlNoIdioma(lang));
      return;
    }
  }
  const locale = IDIOMAS[lang].locale;
  const intl = IDIOMAS[lang].intl || locale;
  const midia = IDIOMAS_MIDIA.includes(lang) ? lang : 'en';
  // O servidor usa o cookie para responder a IA no idioma certo
  document.cookie = `lang=${lang}; path=/; max-age=31536000; SameSite=Lax`;
  document.documentElement.lang = locale;
  if (IDIOMAS[lang].dir) document.documentElement.dir = IDIOMAS[lang].dir;

  // Moeda de cada idioma. Preços e exemplos em "R$" nos textos são convertidos pela cotação (aproximada, só para exibir);
  // o que o profissional lança no financeiro já está na moeda dele, então lá só troca o símbolo (ver toLocaleString abaixo)
  const MOEDAS = { en: ['USD', 0.19, 1], es: ['EUR', 0.17, 1], zh: ['CNY', 1.35, 1], hi: ['INR', 16, 10], ar: ['USD', 0.19, 1], fr: ['EUR', 0.17, 1],
    bn: ['BDT', 22, 10], ru: ['RUB', 15, 10], id: ['IDR', 3000, 1000], de: ['EUR', 0.17, 1], ja: ['JPY', 27, 100] };
  const moeda = MOEDAS[lang];
  const fmtMoeda = moeda && new Intl.NumberFormat(intl, { style: 'currency', currency: moeda[0], maximumFractionDigits: 0 });
  function converterValores(s) {
    if (!moeda || !s.includes('R$')) return s;
    return s.replace(/R\$\s?(\d{1,3}(?:\.\d{3})*|\d+)(?:,(\d{1,2}))?\b(K|k)?/g, (_, int, dec, mil) => {
      const n = (parseInt(int.replace(/\./g, ''), 10) + (dec ? parseInt(dec, 10) / 100 : 0)) * (mil ? 1000 : 1);
      const v = Math.round(n * moeda[1] / moeda[2]) * moeda[2];
      return fmtMoeda.format(v);
    }).replace(/R\$/g, simboloMoeda);
  }
  const simboloMoeda = moeda ? fmtMoeda.formatToParts(0).find(p => p.type === 'currency').value : 'R$';

  let dic = null, padroes = [];
  const feito = new WeakMap(); // nó -> texto que colocamos, para não traduzir de novo

  const norm = s => s.replace(/\s+/g, ' ').trim();
  const escRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

  function montarPadroes() {
    padroes = Object.keys(dic).filter(k => /\{\d\}/.test(k) && dic[k]).map(k => {
      const partes = k.split(/(\{\d\})/);
      const ordem = [];
      const re = partes.map(p => { const m = p.match(/^\{(\d)\}$/); if (m) { ordem.push(+m[1]); return '(.+?)'; } return escRe(p); }).join('');
      return { re: new RegExp('^' + re + '$'), ordem, trad: dic[k], fixo: k.replace(/\{\d\}/g, '').length };
    }).sort((a, b) => b.fixo - a.fixo);
  }

  function t(texto) {
    if (!dic || texto == null) return texto;
    const s = String(texto), chave = norm(s);
    if (!chave) return s;
    let trad = dic[chave];
    if (!trad) {
      // separadores e símbolos nas pontas ("• Treino", "Salvar ✓")
      const m = chave.match(/^([\s•·|:–—\-✓✔🔥💧🎯⏳🏆💤😴📝📏⚡🛒💊⏰]*)(.*?)([\s•·|:–—\-!.✓✔]*)$/u);
      if (m && m[2] && dic[m[2]]) trad = m[1] + dic[m[2]] + m[3];
    }
    if (!trad) {
      for (const p of padroes) {
        const m = chave.match(p.re);
        if (m) { trad = p.trad.replace(/\{(\d)\}/g, (_, i) => m[p.ordem.indexOf(+i) + 1] ?? ''); break; }
      }
    }
    if (!trad) return converterValores(s);
    const ini = s.match(/^\s*/)[0], fim = s.match(/\s*$/)[0];
    return converterValores(ini + trad + fim);
  }

  // Frase com elementos no meio ("Hoje, <strong>45</strong> profissionais..."): traduz inteira,
  // com cada filho virando {0}, {1}..., e devolve os filhos no lugar que a tradução pedir
  function traduzirBloco(el) {
    if (el.dataset.i18nFeito) return true;
    const filhos = [];
    const chave = norm([...el.childNodes].map(c => c.nodeType === 1 ? `{${filhos.push(c) - 1}}` : c.nodeType === 3 ? c.nodeValue : '').join(''));
    const trad = dic && dic[chave];
    if (!trad) return false;
    el.dataset.i18nFeito = '1';
    el.replaceChildren(...trad.split(/(\{\d\})/).filter(Boolean).map(p => {
      const m = p.match(/^\{(\d)\}$/);
      return m && filhos[+m[1]] ? filhos[+m[1]] : document.createTextNode(p);
    }));
    return true;
  }

  const RE_MIDIA_LANDING = new RegExp(`/static/landing/(${IDIOMAS_MIDIA.join('|')})/`);
  const RE_MIDIA_VIDEO = new RegExp(`/static/video/(${IDIOMAS_MIDIA.join('|')})/`);

  function traduzirNo(no) {
    if (no.nodeType === 3) {
      const pai = no.parentNode;
      if (!pai || PULAR.has(pai.nodeName) || pai.closest?.('[data-no-i18n]')) return;
      if (feito.get(no) === no.nodeValue) return;
      const novo = t(no.nodeValue);
      if (novo !== no.nodeValue) no.nodeValue = novo;
      feito.set(no, no.nodeValue);
      return;
    }
    if (no.nodeType !== 1 || no.hasAttribute('data-no-i18n')) return;
    // textarea: o conteúdo é do usuário, mas o placeholder é da tela
    if (no.nodeName === 'TEXTAREA') { for (const a of ATTRS) { const v = no.getAttribute(a); if (v) { const n = t(v); if (n !== v) no.setAttribute(a, n); } } return; }
    if (PULAR.has(no.nodeName)) return;
    if (no.hasAttribute('data-i18n') && traduzirBloco(no)) return;
    for (const a of ATTRS) {
      const v = no.getAttribute(a);
      if (v) { const n = t(v); if (n !== v) no.setAttribute(a, n); }
    }
    if (no.nodeName === 'INPUT' && /^(button|submit)$/.test(no.type) && no.value) no.value = t(no.value);
    // prints da landing e do tour: cada idioma tem os seus em static/landing/<idioma>/
    for (const a of ['src', 'srcset', 'poster', 'href']) {
      const v = no.getAttribute(a);
      if (v && v.includes('/static/landing/') && !RE_MIDIA_LANDING.test(v) && (a !== 'href' || no.nodeName === 'LINK'))
        no.setAttribute(a, v.replaceAll('/static/landing/', `/static/landing/${midia}/`));
      // vídeos com versão no idioma (static/video/<idioma>/) são marcados com data-video-i18n
      const vid = no.closest?.('video[data-video-i18n]');
      if (v && vid && midia !== 'pt' && (a === 'src' || a === 'poster') && v.includes('/static/video/') && !RE_MIDIA_VIDEO.test(v)) {
        no.setAttribute(a, v.replace('/static/video/', `/static/video/${midia}/`));
        if (a === 'src' && vid.currentSrc) { const tocando = !vid.paused; vid.load(); if (tocando) vid.play().catch(() => {}); }
      }
    }
    for (const f of no.childNodes) traduzirNo(f);
  }

  function traduzirTudo() {
    // página que já veio traduzida do servidor: só o que o JS colocar depois
    if (!servidor) {
      document.title = t(document.title);
      traduzirNo(document.body);
    }
    new MutationObserver(lista => {
      for (const m of lista) {
        if (m.type === 'characterData') traduzirNo(m.target);
        else if (m.type === 'attributes') traduzirNo(m.target.nodeType === 1 ? m.target : m.target.parentNode);
        else m.addedNodes.forEach(traduzirNo);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: [...ATTRS, 'src', 'srcset', 'poster'] });
  }

  // alert/confirm/prompt com texto montado no JS
  for (const f of ['alert', 'confirm', 'prompt']) {
    const orig = window[f].bind(window);
    window[f] = (msg, ...r) => orig(t(msg), ...r);
  }

  // Datas e números no formato do idioma (o código chama com 'pt-BR')
  if (lang !== 'pt') {
    for (const [proto, fns] of [[Date.prototype, ['toLocaleDateString', 'toLocaleTimeString', 'toLocaleString']], [Number.prototype, ['toLocaleString']]]) {
      for (const fn of fns) {
        const orig = proto[fn];
        proto[fn] = function (loc, opts, ...r) {
          if (opts && opts.currency === 'BRL' && moeda) opts = { ...opts, currency: moeda[0] };
          return orig.call(this, loc === 'pt-BR' || loc === 'pt' ? intl : loc, opts, ...r);
        };
      }
    }
  }

  // ---------- Seletor de idioma: botão + menu, no visual de cada tela (painel, site e app do aluno) ----------
  const ICONE_GLOBO = '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg>';
  const ICONE_SETA = '<svg class="i18n-seta" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
  const ICONE_OK = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>';
  const CSS_SELETOR = `
.i18n-dd{--dd-bg:var(--app-surface,var(--surface,var(--s1,#fff)));--dd-ink:var(--app-ink,var(--ink,var(--text,#0b1324)));
  --dd-muted:var(--app-muted,var(--muted,#64748b));--dd-line:var(--app-line,var(--line,#e2e8f0));
  --dd-hover:var(--app-surface-2,var(--bg-2,var(--s2,#f1f5f9)));--dd-accent:var(--app-accent,var(--accent-strong,var(--primary,#4d7c0f)));
  --dd-shadow:var(--app-shadow-lg,var(--shadow,0 24px 60px -20px rgb(0 0 0 / .45)));
  position:relative;display:inline-flex;font-family:inherit}
.i18n-btn{display:inline-flex;align-items:center;gap:7px;height:36px;padding:0 10px 0 9px;border-radius:11px;border:1px solid transparent;
  background:transparent;color:inherit;font:inherit;font-size:.86rem;font-weight:700;cursor:pointer;transition:background .15s,border-color .15s}
.i18n-btn:hover,.i18n-btn[aria-expanded="true"]{background:color-mix(in srgb,currentColor 9%,transparent);border-color:color-mix(in srgb,currentColor 14%,transparent)}
.i18n-btn:focus-visible{outline:2px solid var(--dd-accent);outline-offset:2px}
.i18n-seta{opacity:.6;transition:transform .2s}
.i18n-btn[aria-expanded="true"] .i18n-seta{transform:rotate(180deg)}
.i18n-menu{position:absolute;right:0;top:calc(100% + 8px);z-index:10050;min-width:196px;margin:0;padding:6px;list-style:none;
  background:var(--dd-bg);color:var(--dd-ink);border:1px solid var(--dd-line);border-radius:14px;box-shadow:var(--dd-shadow);
  transform-origin:top right;animation:i18n-in .16s cubic-bezier(.16,1,.3,1)}
.i18n-menu[hidden]{display:none}
.i18n-dd.sobe .i18n-menu{top:auto;bottom:calc(100% + 8px);transform-origin:bottom left}
.i18n-dd.esquerda .i18n-menu{right:auto;left:0}
.i18n-titulo{padding:6px 10px 8px;font-size:.7rem;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--dd-muted)}
.i18n-op{display:flex;align-items:center;gap:10px;padding:9px 10px;border-radius:9px;cursor:pointer;font-size:.9rem;font-weight:600;outline:none}
.i18n-op:hover,.i18n-op:focus-visible{background:var(--dd-hover)}
.i18n-op .i18n-cod{margin-left:auto;font-size:.7rem;font-weight:800;color:var(--dd-muted);letter-spacing:.04em}
.i18n-op .i18n-ok{width:16px;color:var(--dd-accent);display:grid;place-items:center}
.i18n-op[aria-selected="true"]{color:var(--dd-accent);font-weight:800}
@keyframes i18n-in{from{opacity:0;transform:translateY(-4px) scale(.96)}to{opacity:1;transform:none}}
.i18n-dd.sobe .i18n-menu{animation-name:i18n-sobe}
@keyframes i18n-sobe{from{opacity:0;transform:translateY(4px) scale(.96)}to{opacity:1;transform:none}}
.i18n-icone .i18n-btn{width:34px;height:34px;padding:0;justify-content:center;border-radius:10px;background:rgba(255,255,255,.1)}
.i18n-icone .i18n-btn .i18n-rot,.i18n-icone .i18n-seta{display:none}
.i18n-completo{display:flex;width:100%}
.i18n-completo .i18n-btn{width:100%;height:40px;padding:0 12px;color:var(--dd-muted);font-weight:600}
.i18n-completo .i18n-btn:hover,.i18n-completo .i18n-btn[aria-expanded="true"]{color:var(--dd-ink)}
.i18n-completo .i18n-seta{margin-left:auto}
@media (prefers-reduced-motion:reduce){.i18n-menu{animation:none}.i18n-seta{transition:none}}`;

  function montarSeletores() {
    if (!document.getElementById('i18n-css')) {
      const st = document.createElement('style'); st.id = 'i18n-css'; st.textContent = CSS_SELETOR; document.head.appendChild(st);
    }
    document.querySelectorAll('[data-i18n-seletor]').forEach((box, n) => {
      if (box.querySelector('.i18n-dd')) return;
      const estilo = box.getAttribute('data-i18n-seletor') || 'codigo'; // codigo | completo | icone
      box.textContent = '';
      box.setAttribute('data-no-i18n', '');
      const dd = document.createElement('div');
      dd.className = 'i18n-dd i18n-' + estilo + (estilo === 'completo' ? ' sobe esquerda' : '');
      const rotulo = estilo === 'completo' ? IDIOMAS[lang].nome : lang.toUpperCase();
      const idMenu = 'i18n-menu-' + n;
      dd.innerHTML = `<button type="button" class="i18n-btn" aria-haspopup="listbox" aria-expanded="false" aria-controls="${idMenu}" aria-label="Idioma / Language: ${IDIOMAS[lang].nome}">
          ${ICONE_GLOBO}<span class="i18n-rot">${rotulo}</span>${ICONE_SETA}</button>
        <ul class="i18n-menu" id="${idMenu}" role="listbox" aria-label="Idioma / Language" hidden>
          <li class="i18n-titulo" role="presentation">Idioma · Language</li>
          ${Object.entries(IDIOMAS).map(([k, v]) => `<li class="i18n-op" role="option" tabindex="-1" data-lang="${k}" aria-selected="${k === lang}" lang="${v.locale}">
            <span class="i18n-ok">${k === lang ? ICONE_OK : ''}</span><span>${v.nome}</span><span class="i18n-cod">${k.toUpperCase()}</span></li>`).join('')}
        </ul>`;
      box.appendChild(dd);
      const btn = dd.querySelector('.i18n-btn'), menu = dd.querySelector('.i18n-menu');
      const ops = [...menu.querySelectorAll('.i18n-op')];

      const fechar = (focar) => {
        if (menu.hidden) return;
        menu.hidden = true; btn.setAttribute('aria-expanded', 'false');
        document.removeEventListener('pointerdown', fora, true);
        if (focar) btn.focus();
      };
      const fora = e => { if (!dd.contains(e.target)) fechar(false); };
      const abrir = () => {
        document.querySelectorAll('.i18n-menu:not([hidden])').forEach(m => m !== menu && m.closest('.i18n-dd').querySelector('.i18n-btn').click());
        menu.hidden = false; btn.setAttribute('aria-expanded', 'true');
        // abre para cima quando não cabe embaixo
        if (estilo !== 'completo') {
          const r = btn.getBoundingClientRect();
          dd.classList.toggle('sobe', r.bottom + menu.offsetHeight + 12 > innerHeight && r.top > menu.offsetHeight + 12);
          dd.classList.toggle('esquerda', r.right - menu.offsetWidth < 8);
        }
        (ops.find(o => o.dataset.lang === lang) || ops[0]).focus();
        document.addEventListener('pointerdown', fora, true);
      };
      const escolher = k => {
        fechar(true);
        if (k === lang) return;
        try { localStorage.setItem('pumpo-lang', k); } catch (e) {}
        if (traduzivel) { location.href = urlNoIdioma(k); return; }
        const u = new URL(location.href); u.searchParams.delete('lang');
        location.href = u.toString();
      };
      btn.addEventListener('click', () => (menu.hidden ? abrir() : fechar(false)));
      btn.addEventListener('keydown', e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); abrir(); } });
      ops.forEach(o => o.addEventListener('click', () => escolher(o.dataset.lang)));
      menu.addEventListener('keydown', e => {
        const i = ops.indexOf(document.activeElement);
        if (e.key === 'Escape') { e.preventDefault(); fechar(true); }
        else if (e.key === 'ArrowDown') { e.preventDefault(); ops[(i + 1) % ops.length].focus(); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); ops[(i - 1 + ops.length) % ops.length].focus(); }
        else if (e.key === 'Home') { e.preventDefault(); ops[0].focus(); }
        else if (e.key === 'End') { e.preventDefault(); ops[ops.length - 1].focus(); }
        else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (i >= 0) escolher(ops[i].dataset.lang); }
        else if (e.key === 'Tab') fechar(false);
      });
    });
  }

  let avisarPronto;
  const pronto = new Promise(r => { avisarPronto = r; });
  window.I18N = { lang, locale, t, idiomas: IDIOMAS, pronto };
  window.t = t;

  function iniciar() {
    montarSeletores();
    if (dic) traduzirTudo();
    document.documentElement.classList.remove('i18n-carregando');
    avisarPronto();
  }

  if (lang === 'pt') {
    avisarPronto();
    document.addEventListener('DOMContentLoaded', montarSeletores);
    return;
  }
  // Esconde a tela até a tradução chegar (no máximo 1,5 s) para não piscar em português
  if (!servidor) document.documentElement.classList.add('i18n-carregando');
  const estilo = document.createElement('style');
  estilo.textContent = 'html.i18n-carregando body{visibility:hidden}';
  document.head.appendChild(estilo);
  const domPronto = new Promise(r => document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', r) : r());
  const carregar = fetch(`/static/i18n/${lang}.json?v=7`).then(r => r.ok ? r.json() : {}).catch(() => ({}));
  const limite = new Promise(r => setTimeout(r, 1500));
  carregar.then(d => { dic = d; montarPadroes(); });
  Promise.race([Promise.all([carregar, domPronto]), limite.then(() => domPronto)]).then(() => {
    if (!dic) carregar.then(() => { montarSeletores(); traduzirTudo(); });
    iniciar();
  });
})();
