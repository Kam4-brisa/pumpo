// Pumpo: fotos de antes e depois com um controle deslizante por cima (ideia do openGym).
// Uso: AntesDepois.montar(elemento, avaliacoes) — avaliacoes = [{data, peso, foto_frente, foto_perfil, foto_costas}], da mais antiga à mais nova.
// Escolhe o ângulo (frente, perfil, costas) e as duas datas; arrasta (ou setas do teclado) para comparar.
(function () {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tr = s => (window.t ? window.t(s) : s);
  const br = d => String(d || '').slice(0, 10).split('-').reverse().join('/');
  const ANGULOS = [['foto_frente', 'Frente'], ['foto_perfil', 'Perfil'], ['foto_costas', 'Costas']];

  function estilos() {
    if (document.getElementById('ad-estilos')) return;
    const s = document.createElement('style');
    s.id = 'ad-estilos';
    s.textContent = `
      .ad { display: grid; gap: 10px; }
      .ad-linha { display: flex; gap: 6px; align-items: center; overflow-x: auto; scrollbar-width: none; padding-bottom: 2px; }
      .ad-linha::-webkit-scrollbar { display: none; }
      .ad-rot { font-size: .72rem; font-weight: 800; text-transform: uppercase; letter-spacing: .04em; opacity: .65; min-width: 52px; flex-shrink: 0; }
      .ad-chip { flex-shrink: 0; border: 1px solid var(--app-line, #e2e8f0); background: transparent; color: inherit; border-radius: 999px;
                 padding: 6px 12px; font: inherit; font-size: .82rem; font-weight: 700; cursor: pointer; }
      .ad-chip.on { background: var(--app-accent, #4d7c0f); border-color: var(--app-accent, #4d7c0f); color: #fff; }
      .ad-chip:disabled { opacity: .35; cursor: default; }
      .ad-palco { position: relative; aspect-ratio: 3 / 4; max-height: 520px; width: 100%; margin: 0 auto; border-radius: 14px; overflow: hidden;
                  background: rgba(127,127,127,.12); touch-action: pan-y; user-select: none; -webkit-user-select: none; cursor: ew-resize; }
      .ad-palco img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; pointer-events: none; }
      .ad-palco .ad-antes { clip-path: inset(0 calc(100% - var(--ad-pos, 50%)) 0 0); }
      .ad-barra { position: absolute; top: 0; bottom: 0; left: var(--ad-pos, 50%); width: 2px; margin-left: -1px; background: #fff; box-shadow: 0 0 6px rgba(0,0,0,.4); }
      .ad-alca { position: absolute; top: 50%; left: var(--ad-pos, 50%); width: 38px; height: 38px; margin: -19px 0 0 -19px; border-radius: 50%;
                 background: #fff; color: #0f172a; display: grid; place-items: center; box-shadow: 0 2px 10px rgba(0,0,0,.35); font-size: .8rem; }
      .ad-palco:focus-visible { outline: 3px solid var(--app-accent, #4d7c0f); outline-offset: 2px; }
      .ad-tag { position: absolute; top: 10px; padding: 4px 9px; border-radius: 8px; background: rgba(15,23,42,.72); color: #fff; font-size: .75rem; font-weight: 700; }
      .ad-tag.a { left: 10px; } .ad-tag.d { right: 10px; }
      .ad-resumo { font-size: .85rem; text-align: center; opacity: .8; }
      .ad-vazio { font-size: .88rem; opacity: .7; text-align: center; padding: 18px 8px; }`;
    document.head.appendChild(s);
  }

  function montar(el, avaliacoes) {
    if (!el) return;
    estilos();
    const comFoto = (avaliacoes || []).filter(a => a && ANGULOS.some(([k]) => a[k]));
    if (comFoto.length < 2) {
      el.innerHTML = `<div class="ad-vazio">${esc(tr(comFoto.length ? 'Registre fotos em mais uma avaliação para comparar o antes e depois.' : 'Nenhuma foto registrada ainda.'))}</div>`;
      return;
    }
    // ângulo com mais avaliações fotografadas; antes = a primeira com esse ângulo, depois = a última
    const conta = k => comFoto.filter(a => a[k]).length;
    const st = { angulo: ANGULOS.map(([k]) => k).sort((x, y) => conta(y) - conta(x))[0], antes: null, depois: null, pos: 50 };
    const datas = () => comFoto.filter(a => a[st.angulo]);
    function ajustar() {
      const d = datas();
      if (!d.includes(st.antes)) st.antes = d[0];
      if (!d.includes(st.depois) || st.depois === st.antes) st.depois = d[d.length - 1];
    }

    function render() {
      ajustar();
      const d = datas();
      const chipsData = (qual, outro) => d.map((a, i) =>
        `<button type="button" class="ad-chip ${a === st[qual] ? 'on' : ''}" data-q="${qual}" data-i="${i}" ${a === st[outro] ? 'disabled' : ''}>${esc(br(a.data))}</button>`).join('');
      const pesoTxt = st.antes.peso && st.depois.peso ? (() => {
        const diff = st.depois.peso - st.antes.peso;
        return `${st.antes.peso} kg → ${st.depois.peso} kg (${diff > 0 ? '+' : ''}${diff.toFixed(1)} kg)`;
      })() : '';
      el.innerHTML = `<div class="ad">
        <div class="ad-linha">${ANGULOS.map(([k, n]) => `<button type="button" class="ad-chip ${k === st.angulo ? 'on' : ''}" data-ang="${k}" ${conta(k) < 2 ? 'disabled' : ''}>${esc(tr(n))}</button>`).join('')}</div>
        <div class="ad-linha"><span class="ad-rot">${esc(tr('Antes'))}</span>${chipsData('antes', 'depois')}</div>
        <div class="ad-linha"><span class="ad-rot">${esc(tr('Depois'))}</span>${chipsData('depois', 'antes')}</div>
        <div class="ad-palco" tabindex="0" role="slider" aria-label="${esc(tr('Comparar antes e depois'))}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${st.pos}" style="--ad-pos:${st.pos}%">
          <img class="ad-depois" src="${esc(st.depois[st.angulo])}" alt="${esc(tr('Depois'))} ${esc(br(st.depois.data))}">
          <img class="ad-antes" src="${esc(st.antes[st.angulo])}" alt="${esc(tr('Antes'))} ${esc(br(st.antes.data))}">
          <span class="ad-barra"></span><span class="ad-alca"><i class="fa-solid fa-left-right"></i></span>
          <span class="ad-tag a">${esc(br(st.antes.data))}</span><span class="ad-tag d">${esc(br(st.depois.data))}</span>
        </div>
        ${pesoTxt ? `<div class="ad-resumo">${esc(pesoTxt)}</div>` : ''}
      </div>`;
      ligarPalco(el.querySelector('.ad-palco'));
    }

    function ligarPalco(palco) {
      const mover = pos => {
        st.pos = Math.max(0, Math.min(100, Math.round(pos)));
        palco.style.setProperty('--ad-pos', st.pos + '%');
        palco.setAttribute('aria-valuenow', st.pos);
      };
      const daX = x => { const r = palco.getBoundingClientRect(); mover((x - r.left) / r.width * 100); };
      palco.addEventListener('pointerdown', e => { palco.setPointerCapture(e.pointerId); daX(e.clientX); });
      palco.addEventListener('pointermove', e => { if (palco.hasPointerCapture(e.pointerId)) daX(e.clientX); });
      palco.addEventListener('keydown', e => {
        const passo = { ArrowLeft: -5, ArrowRight: 5, Home: -100, End: 100 }[e.key];
        if (passo == null) return;
        e.preventDefault();
        mover(st.pos + passo);
      });
    }

    el.onclick = e => {
      const b = e.target.closest('.ad-chip');
      if (!b || b.disabled) return;
      if (b.dataset.ang) st.angulo = b.dataset.ang;
      else st[b.dataset.q] = datas()[+b.dataset.i];
      render();
    };
    render();
  }

  window.AntesDepois = { montar };
})();
