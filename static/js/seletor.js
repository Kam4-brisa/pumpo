// Pumpo: troca o <select> nativo (lista do navegador, ilegível no tema escuro) por uma lista do próprio app.
// O <select> continua no DOM: .value, onchange e o código das páginas funcionam igual.
// Uso: Seletor.ligar(select) ou <select data-seletor> (ligado sozinho).
(function () {
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const semAcento = s => String(s || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const protoValor = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');
  let pop, aberto = null;

  function criarPop() {
    pop = document.createElement('div');
    pop.className = 'bs-pop sl-pop';
    pop.hidden = true;
    pop.innerHTML = '<input class="sl-busca" type="text" placeholder="Buscar…" aria-label="Buscar na lista"><div class="sl-lista" role="listbox"></div>';
    document.body.appendChild(pop);
    pop.addEventListener('mousedown', e => { if (!e.target.closest('.sl-busca')) e.preventDefault(); });
    pop.addEventListener('click', e => {
      const el = e.target.closest('.bs-item');
      if (el && aberto) escolher(+el.dataset.i);
    });
    pop.querySelector('.sl-busca').addEventListener('input', () => aberto && render());
    pop.querySelector('.sl-busca').addEventListener('keydown', teclas);
    document.addEventListener('mousedown', e => { if (aberto && !pop.contains(e.target) && !aberto.btn.contains(e.target)) fechar(); });
    window.addEventListener('resize', fechar);
    document.addEventListener('scroll', e => { if (aberto && !pop.contains(e.target)) posicionar(); }, true);
  }

  function opcoes(sel) {
    return [...sel.options].map((o, i) => ({ i, texto: o.textContent, valor: o.value, off: o.disabled }));
  }

  function rotulo(s) {
    // valor salvo que não existe mais na lista: mostra o "Selecione..." em vez de ficar em branco
    const o = s.options[s.selectedIndex] || [...s.options].find(x => x.value === '');
    s._sl.txt.textContent = o ? o.textContent : '';
    s._sl.btn.classList.toggle('vazio', !o || o.value === '');
    s._sl.btn.disabled = s.disabled;
  }

  function posicionar() {
    // no seletor de aluno a lista acompanha a caixa inteira (com avatar), não só o texto
    const r = (aberto.btn.closest('.ed-aluno') || aberto.btn).getBoundingClientRect();
    pop.style.left = Math.min(r.left, window.innerWidth - Math.max(r.width, 220) - 8) + 'px';
    pop.style.width = Math.max(r.width, 220) + 'px';
    const alto = Math.min(pop.scrollHeight, 340), abaixo = window.innerHeight - r.bottom;
    if (abaixo < alto + 12 && r.top > abaixo) { pop.style.top = ''; pop.style.bottom = (window.innerHeight - r.top + 6) + 'px'; }
    else { pop.style.bottom = ''; pop.style.top = (r.bottom + 6) + 'px'; }
  }

  function render() {
    const termo = semAcento(pop.querySelector('.sl-busca').value.trim());
    const lista = opcoes(aberto.sel).filter(o => !termo || semAcento(o.texto).includes(termo));
    aberto.lista = lista;
    const box = pop.querySelector('.sl-lista');
    box.innerHTML = lista.length ? lista.map((o, k) => `
      <div class="bs-item ${o.valor === '' ? 'sl-nulo' : ''} ${o.i === aberto.sel.selectedIndex ? 'sel' : ''} ${o.off ? 'off' : ''}" role="option" data-i="${k}"
           aria-selected="${o.i === aberto.sel.selectedIndex}">
        <span class="bs-nome">${esc(o.texto)}</span>${o.i === aberto.sel.selectedIndex ? '<i class="fa-solid fa-check"></i>' : ''}
      </div>`).join('') : '<div class="bs-nada">Nada encontrado</div>';
    const atual = lista.findIndex(o => o.i === aberto.sel.selectedIndex);
    aberto.ativo = atual >= 0 ? atual : 0;
    marcar();
  }

  function marcar() {
    pop.querySelectorAll('.bs-item').forEach(el => el.classList.toggle('on', +el.dataset.i === aberto.ativo));
    pop.querySelector('.bs-item.on')?.scrollIntoView({ block: 'nearest' });
  }

  function abrir(sel) {
    if (!pop) criarPop();
    if (aberto && aberto.sel === sel) return fechar();
    fechar();
    aberto = { sel, btn: sel._sl.btn, lista: [], ativo: 0 };
    const busca = pop.querySelector('.sl-busca');
    busca.value = '';
    busca.hidden = sel.options.length < 8;
    render();
    pop.hidden = false;
    aberto.btn.setAttribute('aria-expanded', 'true');
    posicionar();
    (busca.hidden ? aberto.btn : busca).focus();
  }

  function fechar() {
    if (!aberto) return;
    pop.hidden = true;
    aberto.btn.setAttribute('aria-expanded', 'false');
    aberto = null;
  }

  function escolher(k) {
    const o = aberto.lista[k];
    if (!o || o.off) return;
    const { sel, btn } = aberto;
    fechar();
    btn.focus();
    if (sel.selectedIndex === o.i) return;
    const antes = sel.selectedIndex;
    sel.selectedIndex = o.i;
    rotulo(sel);
    sel.dispatchEvent(new Event('change', { bubbles: true }));
    // se o onchange desfez a troca (ex.: "tem alterações não salvas"), o rótulo acompanha
    if (sel.selectedIndex !== o.i || antes === sel.selectedIndex) rotulo(sel);
  }

  function teclas(e) {
    if (!aberto) return;
    const n = aberto.lista.length;
    if (e.key === 'ArrowDown') { aberto.ativo = (aberto.ativo + 1) % n; marcar(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { aberto.ativo = (aberto.ativo - 1 + n) % n; marcar(); e.preventDefault(); }
    else if (e.key === 'Enter') { escolher(aberto.ativo); e.preventDefault(); }
    else if (e.key === 'Escape') { const b = aberto.btn; fechar(); b.focus(); e.preventDefault(); e.stopPropagation(); }
    else if (e.key === 'Tab') fechar();
  }

  function ligar(sel) {
    if (sel._sl) return;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'sl-btn ' + sel.className;
    btn.setAttribute('aria-haspopup', 'listbox');
    btn.setAttribute('aria-expanded', 'false');
    if (sel.getAttribute('aria-label')) btn.setAttribute('aria-label', sel.getAttribute('aria-label'));
    btn.innerHTML = '<span class="sl-txt"></span><i class="fa-solid fa-chevron-down sl-seta"></i>';
    sel._sl = { btn, txt: btn.querySelector('.sl-txt') };
    sel.classList.add('sl-nativo');
    sel.tabIndex = -1;
    sel.setAttribute('aria-hidden', 'true');
    sel.after(btn);
    // .value = ... pelo código também atualiza o rótulo
    Object.defineProperty(sel, 'value', {
      configurable: true,
      get() { return protoValor.get.call(this); },
      set(v) { protoValor.set.call(this, v); rotulo(this); },
    });
    new MutationObserver(() => { rotulo(sel); if (aberto && aberto.sel === sel) render(); })
      .observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled'] });
    sel.addEventListener('change', () => rotulo(sel));
    btn.addEventListener('click', () => abrir(sel));
    btn.addEventListener('keydown', e => {
      if (aberto && aberto.sel === sel) return teclas(e);
      if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) { abrir(sel); e.preventDefault(); }
    });
    // o <label> em volta do select abre a lista em vez de focar o select escondido
    sel.closest('label')?.addEventListener('click', e => { if (e.target === sel) return; if (!e.target.closest('.sl-btn')) { e.preventDefault(); btn.click(); } });
    rotulo(sel);
  }

  function ligarTodos(raiz = document) { raiz.querySelectorAll('select[data-seletor]').forEach(ligar); }
  document.addEventListener('DOMContentLoaded', () => ligarTodos());
  window.Seletor = { ligar, ligarTodos, fechar };
})();
