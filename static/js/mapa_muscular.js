// Pumpo: mapa muscular (ideia do openGym, desenho e regras nossos).
// Uso: MapaMuscular.montar(elemento, mapa, { faixa: [10, 20] }) — mapa vem de /api/analise (campo "mapa").
// Três modos: séries da semana, recuperação e o que está sem treino. Corpo de frente e de costas.
(function () {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tr = s => (window.t ? window.t(s) : s);
  const fmt = (s, ...a) => tr(s).replace(/\{(\d+)\}/g, (_, i) => a[i]);

  // Regiões de cada grupo, de frente (f) e de costas (c), num corpo de 200 × 400
  const el = (cx, cy, rx, ry) => `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}"/>`;
  const par = (cx, cy, rx, ry) => el(100 - cx, cy, rx, ry) + el(100 + cx, cy, rx, ry);
  const REGIOES = {
    f: {
      'Ombros': par(39, 80, 15, 13),
      'Peito': '<path d="M99 70 L76 70 Q66 74 68 92 Q72 106 99 104 Z"/><path d="M101 70 L124 70 Q134 74 132 92 Q128 106 101 104 Z"/>',
      'Bíceps': par(48, 116, 9, 20),
      'Antebraço': par(55, 164, 8, 22),
      'Abdômen e core': '<rect x="81" y="110" width="38" height="66" rx="12"/>',
      'Quadríceps': par(16, 238, 14, 40),
      'Panturrilha': par(18, 322, 9, 26),
    },
    c: {
      'Ombros': par(39, 80, 15, 13),
      'Costas': '<path d="M99 66 L80 68 Q68 76 72 104 Q78 140 99 150 Z"/><path d="M101 66 L120 68 Q132 76 128 104 Q122 140 101 150 Z"/>',
      'Tríceps': par(48, 116, 9, 20),
      'Antebraço': par(55, 164, 8, 22),
      'Glúteos': par(12, 196, 13, 15),
      'Posterior de coxa': par(16, 246, 13, 34),
      'Panturrilha': par(18, 318, 10, 27),
    },
  };
  // silhueta neutra por baixo dos músculos
  const SILHUETA = `<circle cx="100" cy="30" r="19"/><rect x="91" y="46" width="18" height="16" rx="6"/>
    <rect x="66" y="62" width="68" height="132" rx="24"/><rect x="72" y="172" width="56" height="40" rx="16"/>
    ${[-1, 1].map(s => `<rect x="${s < 0 ? 40 : 136}" y="70" width="24" height="70" rx="12"/>
      <rect x="${s < 0 ? 37 : 139}" y="136" width="20" height="58" rx="10"/><circle cx="${100 + s * 54}" cy="200" r="9"/>
      <rect x="${s < 0 ? 70 : 102}" y="196" width="28" height="92" rx="14"/><rect x="${s < 0 ? 72 : 104}" y="284" width="24" height="76" rx="12"/>
      <ellipse cx="${100 + s * 16}" cy="368" rx="13" ry="7"/>`).join('')}`;

  const MODOS = {
    volume: {
      nome: 'Séries da semana',
      dica: f => fmt('Séries nos últimos 7 dias. Verde: {0} a {1} por semana, o usual para hipertrofia.', f[0], f[1]),
      cor: (g, f) => !g.series_7d ? 'vazio' : g.series_7d < f[0] ? 'pouco' : g.series_7d > f[1] ? 'alto' : 'bom',
      texto: g => fmt(g.series_7d === 1 ? '{0} série' : '{0} séries', g.series_7d),
      legenda: f => [['vazio', 'Nenhuma'], ['pouco', fmt('Menos de {0}', f[0])], ['bom', fmt('De {0} a {1}', f[0], f[1])], ['alto', fmt('Mais de {0}', f[1])]],
    },
    recuperacao: {
      nome: 'Recuperação',
      dica: () => tr('Quanto do último treino de cada grupo ainda pesa. Cada grupo tem seu tempo: pernas e costas demoram até 3 dias, braços, panturrilha e abdômen uns 2. Treino mais pesado (esforço alto) cansa mais.'),
      cor: g => g.dias == null ? 'vazio' : { pronto: 'bom', recuperando: 'pouco', cansado: 'ruim' }[g.recuperacao],
      texto: g => {
        if (g.dias == null) return tr('Sem treino');
        const base = fmt({ pronto: 'Recuperado ({0}% de fadiga)', recuperando: 'Recuperando ({0}% de fadiga)', cansado: 'Cansado ({0}% de fadiga)' }[g.recuperacao], Math.round(g.fadiga * 100));
        if (!g.pronto_em_h) return base;
        return base + ' · ' + (g.pronto_em_h >= 36 ? fmt('pronto em ~{0} dias', Math.round(g.pronto_em_h / 24)) : fmt('pronto em ~{0} h', g.pronto_em_h));
      },
      legenda: () => [['bom', 'Recuperado'], ['pouco', 'Recuperando'], ['ruim', 'Cansado'], ['vazio', 'Sem treino']],
    },
    sem_treino: {
      nome: 'Sem treino',
      dica: () => tr('Dias desde o último treino de cada grupo, nos últimos 60 dias.'),
      cor: g => ({ em_dia: 'bom', faz_tempo: 'pouco', esquecido: 'ruim' }[g.sem_treino]),
      texto: g => g.dias == null ? tr('Nenhum treino em 60 dias') : g.dias === 0 ? tr('Treinou hoje') : fmt(g.dias === 1 ? 'Há {0} dia' : 'Há {0} dias', g.dias),
      legenda: () => [['bom', 'Até 7 dias'], ['pouco', 'De 8 a 14 dias'], ['ruim', 'Mais de 14 dias']],
    },
  };

  function estilos() {
    if (document.getElementById('mm-estilos')) return;
    const s = document.createElement('style');
    s.id = 'mm-estilos';
    s.textContent = `
      .mm { --mm-base: rgba(127,127,127,.45); --mm-sil: rgba(127,127,127,.16);
            --mm-pouco: #f59e0b; --mm-bom: var(--app-accent, #4d7c0f); --mm-alto: #0284c7; --mm-ruim: #dc2626; display: grid; gap: 12px; }
      .mm-seg { display: inline-flex; border: 1px solid var(--app-line, #e2e8f0); border-radius: 10px; overflow: hidden; justify-self: start; max-width: 100%; }
      .mm-seg button { font: inherit; font-size: .8rem; font-weight: 700; padding: 6px 12px; border: 0; background: transparent; color: inherit; cursor: pointer; opacity: .75; }
      .mm-seg button + button { border-left: 1px solid var(--app-line, #e2e8f0); }
      .mm-seg button.on { background: var(--app-accent-soft, rgba(77,124,15,.12)); color: var(--app-accent-strong, #4d7c0f); opacity: 1; }
      .mm-dica { margin: 0; font-size: .8rem; opacity: .7; line-height: 1.4; }
      .mm-corpos { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; max-width: 420px; width: 100%; justify-self: center; }
      .mm-corpo { display: grid; justify-items: center; gap: 4px; font-size: .72rem; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; opacity: .9; }
      .mm-corpo svg { width: 100%; height: auto; max-height: 360px; }
      .mm-sil { fill: var(--mm-sil); }
      .mm-g > * { stroke: var(--mm-fundo, #fff); stroke-width: 2; transition: fill .2s; }
      .mm-g { cursor: default; } .mm-g:hover > * { filter: brightness(1.1); }
      .mm-g.vazio > * { fill: var(--mm-base); } .mm-g.pouco > * { fill: var(--mm-pouco); } .mm-g.bom > * { fill: var(--mm-bom); }
      .mm-g.alto > * { fill: var(--mm-alto); } .mm-g.ruim > * { fill: var(--mm-ruim); }
      .mm-leg { display: flex; gap: 12px; flex-wrap: wrap; font-size: .78rem; opacity: .85; justify-content: center; }
      .mm-leg span { display: inline-flex; align-items: center; gap: 6px; }
      .mm-leg i { width: 11px; height: 11px; border-radius: 3px; display: inline-block; }
      .mm-leg i.vazio { background: var(--mm-base); } .mm-leg i.pouco { background: var(--mm-pouco); } .mm-leg i.bom { background: var(--mm-bom); }
      .mm-leg i.alto { background: var(--mm-alto); } .mm-leg i.ruim { background: var(--mm-ruim); }
      .mm-lista { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 4px 14px; font-size: .82rem; }
      .mm-lista div { display: flex; align-items: center; gap: 8px; padding: 3px 0; }
      .mm-lista b { font-weight: 700; } .mm-lista small { margin-left: auto; opacity: .7; white-space: nowrap; }
      .mm-lista i { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
      .mm-lista i.vazio { background: var(--mm-base); } .mm-lista i.pouco { background: var(--mm-pouco); } .mm-lista i.bom { background: var(--mm-bom); }
      .mm-lista i.alto { background: var(--mm-alto); } .mm-lista i.ruim { background: var(--mm-ruim); }
      @media (max-width: 480px) { .mm-seg { width: 100%; } .mm-seg button { flex: 1; padding: 7px 4px; font-size: .74rem; } }`;
    document.head.appendChild(s);
  }

  function montar(alvo, mapa, opcoes = {}) {
    if (!alvo) return;
    estilos();
    const faixa = opcoes.faixa || [10, 20];
    const modos = (opcoes.modos || Object.keys(MODOS)).filter(m => MODOS[m]);
    let modo = modos.includes(opcoes.modo) ? opcoes.modo : modos[0];
    const porGrupo = Object.fromEntries((mapa || []).map(g => [g.grupo, g]));

    function corpo(lado, titulo) {
      const m = MODOS[modo];
      const partes = Object.entries(REGIOES[lado]).map(([grupo, svg]) => {
        const g = porGrupo[grupo];
        if (!g) return '';
        return `<g class="mm-g ${m.cor(g, faixa)}"><title>${esc(tr(grupo))}: ${esc(m.texto(g))}</title>${svg}</g>`;
      }).join('');
      return `<div class="mm-corpo"><svg viewBox="0 0 200 380" role="img" aria-label="${esc(tr(titulo))}"><g class="mm-sil">${SILHUETA}</g>${partes}</svg>${esc(tr(titulo))}</div>`;
    }

    function render() {
      const m = MODOS[modo];
      const lista = (mapa || []).map(g => `<div><i class="${m.cor(g, faixa)}"></i><b>${esc(tr(g.grupo))}</b><small>${esc(m.texto(g))}</small></div>`).join('');
      alvo.innerHTML = `<div class="mm">
        ${modos.length > 1 ? `<div class="mm-seg" role="group" aria-label="${esc(tr('Modo do mapa'))}">${modos.map(k =>
          `<button type="button" class="${k === modo ? 'on' : ''}" data-modo="${k}">${esc(tr(MODOS[k].nome))}</button>`).join('')}</div>` : ''}
        <p class="mm-dica">${esc(m.dica(faixa))}</p>
        <div class="mm-corpos">${corpo('f', 'Frente')}${corpo('c', 'Costas')}</div>
        <div class="mm-leg">${m.legenda(faixa).map(([c, n]) => `<span><i class="${c}"></i>${esc(tr(n))}</span>`).join('')}</div>
        <div class="mm-lista">${lista}</div>
      </div>`;
    }

    // contorno entre os músculos na cor do fundo do cartão (o app do aluno não tem as variáveis do painel)
    for (let n = alvo; n && n !== document.documentElement; n = n.parentElement) {
      const bg = getComputedStyle(n).backgroundColor;
      if (bg && bg !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(bg)) { alvo.style.setProperty('--mm-fundo', bg); break; }
    }

    alvo.onclick = e => {
      const b = e.target.closest('[data-modo]');
      if (!b) return;
      modo = b.dataset.modo;
      render();
    };
    render();
  }

  window.MapaMuscular = { montar };
})();
