// Pumpo: busca com sugestões para campos de texto (alimentos, exercícios).
// Uso: Busca.ligar(input, { itens: () => [{ valor, detalhe?, icone? }], aoEscolher(item), vazio?(texto) })
(function () {
  const semAcento = s => String(s || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  let caixa, atual = null, silencio = false;

  function criarCaixa() {
    caixa = document.createElement('div');
    caixa.className = 'bs-pop';
    caixa.setAttribute('role', 'listbox');
    caixa.hidden = true;
    document.body.appendChild(caixa);
    caixa.addEventListener('mousedown', e => e.preventDefault()); // não tira o foco do campo
    caixa.addEventListener('click', e => {
      const el = e.target.closest('.bs-item');
      if (el && atual) escolher(+el.dataset.i);
    });
    window.addEventListener('resize', fechar);
    document.addEventListener('scroll', () => atual && posicionar(), true);
  }

  function posicionar() {
    const r = atual.input.getBoundingClientRect();
    const abaixo = window.innerHeight - r.bottom;
    const alto = Math.min(caixa.scrollHeight, 300);
    caixa.style.left = r.left + 'px';
    caixa.style.width = Math.max(r.width, 260) + 'px';
    if (abaixo < alto + 12 && r.top > abaixo) {
      caixa.style.top = ''; caixa.style.bottom = (window.innerHeight - r.top + 6) + 'px';
    } else {
      caixa.style.bottom = ''; caixa.style.top = (r.bottom + 6) + 'px';
    }
  }

  function destacar(texto, termo) {
    if (!termo) return esc(texto);
    const i = semAcento(texto).indexOf(semAcento(termo));
    if (i < 0) return esc(texto);
    return esc(texto.slice(0, i)) + '<mark>' + esc(texto.slice(i, i + termo.length)) + '</mark>' + esc(texto.slice(i + termo.length));
  }

  function filtrar(cfg, termo) {
    const t = semAcento(termo.trim());
    const todos = cfg.itens();
    if (!t) return todos.slice(0, 40);
    const palavras = t.split(/\s+/);
    return todos
      .map(it => { const n = semAcento(it.valor); return { it, n, ok: palavras.every(p => n.includes(p)) }; })
      .filter(x => x.ok)
      .sort((a, b) => (b.n.startsWith(t) - a.n.startsWith(t)) || a.n.length - b.n.length)
      .slice(0, 40)
      .map(x => x.it);
  }

  function render() {
    const { input, cfg } = atual;
    const termo = input.value;
    const lista = filtrar(cfg, termo);
    atual.lista = lista;
    const exato = lista.some(it => semAcento(it.valor) === semAcento(termo.trim()));
    const extra = termo.trim() && !exato && cfg.vazio ? cfg.vazio(termo.trim()) : null;
    atual.extra = extra;
    if (!lista.length && !extra) {
      caixa.innerHTML = `<div class="bs-nada">Nada encontrado para "${esc(termo.trim())}"</div>`;
    } else {
      caixa.innerHTML = lista.map((it, i) => `
        <div class="bs-item" role="option" id="bs-${i}" data-i="${i}">
          ${it.icone ? `<i class="${esc(it.icone)}"></i>` : ''}
          <span class="bs-nome">${destacar(it.valor, termo.trim())}${it.grupo ? `<em>${esc(it.grupo)}</em>` : ''}</span>
          ${it.detalhe ? `<small>${esc(it.detalhe)}</small>` : ''}
        </div>`).join('') +
        (extra ? `<div class="bs-item bs-extra" role="option" id="bs-${lista.length}" data-i="${lista.length}"><i class="fa-solid fa-plus"></i><span class="bs-nome">${esc(extra.rotulo)}</span></div>` : '');
    }
    atual.ativo = lista.length || extra ? 0 : -1;
    marcar();
    caixa.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    posicionar();
  }

  function marcar() {
    caixa.querySelectorAll('.bs-item').forEach(el => el.classList.toggle('on', +el.dataset.i === atual.ativo));
    const on = caixa.querySelector('.bs-item.on');
    if (on) { on.scrollIntoView({ block: 'nearest' }); atual.input.setAttribute('aria-activedescendant', on.id); }
  }

  function escolher(i) {
    const { input, cfg, lista, extra } = atual;
    if (i < lista.length) {
      input.value = lista[i].valor;
      fechar();
      silencio = true;
      input.dispatchEvent(new Event('input', { bubbles: true }));
      silencio = false;
      cfg.aoEscolher && cfg.aoEscolher(lista[i]);
    } else if (extra) {
      fechar();
      extra.acao();
    }
  }

  function fechar() {
    if (!caixa) return;
    caixa.hidden = true;
    if (atual) atual.input.setAttribute('aria-expanded', 'false');
    atual = null;
  }

  function ligar(input, cfg) {
    if (!caixa) criarCaixa();
    input.setAttribute('autocomplete', 'off');
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-expanded', 'false');
    const abrir = () => { atual = { input, cfg, lista: [], ativo: -1 }; render(); };
    input.addEventListener('focus', abrir);
    input.addEventListener('input', () => { if (silencio) return; if (!atual || atual.input !== input) abrir(); else render(); });
    input.addEventListener('blur', () => setTimeout(() => { if (atual && atual.input === input) fechar(); }, 120));
    input.addEventListener('keydown', e => {
      if (!atual || atual.input !== input) { if (e.key === 'ArrowDown') { abrir(); e.preventDefault(); } return; }
      const total = atual.lista.length + (atual.extra ? 1 : 0);
      if (e.key === 'ArrowDown') { atual.ativo = (atual.ativo + 1) % total; marcar(); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { atual.ativo = (atual.ativo - 1 + total) % total; marcar(); e.preventDefault(); }
      else if (e.key === 'Enter' && atual.ativo >= 0 && total) { escolher(atual.ativo); e.preventDefault(); e.stopPropagation(); }
      else if (e.key === 'Escape') { fechar(); e.stopPropagation(); }
      else if (e.key === 'Tab') fechar();
    });
  }

  window.Busca = { ligar, fechar };
})();
