// Pumpo: anamnese do aluno aplicada no editor de dieta/treino (aviso no topo + conflito em cada linha).
(function () {
  const semAcento = s => String(s || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const ICONE = { alto: 'fa-triangle-exclamation', medio: 'fa-circle-exclamation', info: 'fa-circle-info' };
  let estado = { regras: [], sugestoes: {}, tem: false, alunoId: null };

  // termo no começo de uma palavra: "ovo" pega "Ovo, cozido" e "ovos", mas não "novo"
  const casa = (nome, termo) => new RegExp('(^|[^a-z])' + termo.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).test(nome);

  function conflito(texto) {
    // "Leite, de coco" -> "leite de coco" (a TACO separa com vírgulas)
    const nome = semAcento(texto).replace(/[^a-z0-9-]+/g, ' ').trim();
    if (!nome) return null;
    const ordem = { alto: 0, medio: 1, info: 2 };
    let achado = null;
    for (const r of estado.regras) {
      if ((r.excecoes || []).some(x => nome.includes(x))) continue;
      if (r.termos.some(t => casa(nome, t)) && (!achado || ordem[r.nivel] < ordem[achado.nivel])) achado = r;
    }
    return achado;
  }

  function render(box, d, alunoId, area) {
    if (d.sem_permissao) { box.hidden = true; return; }
    box.hidden = false;
    if (!d.tem_anamnese) {
      box.className = 'ana-aviso vazio';
      box.innerHTML = `<i class="fa-solid fa-notes-medical"></i><span>Este aluno ainda não tem anamnese. Com ela, o editor avisa sobre alergias, lesões e restrições.</span>
        <a href="/org_panel" class="ana-link">Preencher no painel</a>`;
      return;
    }
    const altos = d.avisos.filter(a => a.nivel === 'alto').length;
    box.className = 'ana-aviso' + (altos ? ' tem-alto' : '');
    const aberto = (() => { try { return localStorage.getItem('pumpo-ana-aberto') !== '0'; } catch { return true; } })();
    box.innerHTML = `
      <button type="button" class="ana-topo" aria-expanded="${aberto}">
        <i class="fa-solid fa-notes-medical"></i>
        <strong>Anamnese</strong>
        <span class="ana-resumo"><span>${altos ? (altos === 1 ? '1 ponto de atenção' : `${altos} pontos de atenção`) : 'sem restrições importantes'}</span>${d.regras.length
          ? `<span> · ${area === 'dieta' ? 'alimentos em conflito ficam marcados' : 'exercícios em conflito ficam marcados'}</span>` : ''}</span>
        <i class="fa-solid fa-chevron-down ana-seta"></i>
      </button>
      <div class="ana-lista" ${aberto ? '' : 'hidden'}>
        ${d.avisos.map(a => `<div class="ana-item ${a.nivel}"><i class="fa-solid ${ICONE[a.nivel]}"></i><div><b>${esc(a.titulo)}</b><span>${esc(a.texto)}</span></div></div>`).join('') ||
          '<div class="ana-item info"><i class="fa-solid fa-circle-check"></i><div><span>Nada na anamnese que afete esta prescrição.</span></div></div>'}
      </div>`;
    box.querySelector('.ana-topo').addEventListener('click', e => {
      const b = e.currentTarget, abrir = b.getAttribute('aria-expanded') !== 'true';
      b.setAttribute('aria-expanded', abrir);
      box.querySelector('.ana-lista').hidden = !abrir;
      try { localStorage.setItem('pumpo-ana-aberto', abrir ? '1' : '0'); } catch {}
    });
  }

  async function carregar(alunoId, area, box) {
    estado = { regras: [], sugestoes: {}, tem: false, alunoId };
    if (!alunoId) { box.hidden = true; return estado; }
    try {
      const r = await fetch(`/api/org/anamnese_alertas/${encodeURIComponent(alunoId)}?area=${area}`);
      const d = r.ok ? await r.json() : { sem_permissao: true, avisos: [], regras: [] };
      if (estado.alunoId !== alunoId) return estado; // trocou de aluno no meio
      estado = { regras: d.regras || [], sugestoes: d.sugestoes || {}, tem: !!d.tem_anamnese, alunoId };
      render(box, d, alunoId, area);
    } catch {
      box.hidden = true;
    }
    return estado;
  }

  // Preenche só campos vazios do modal "Gerar com IA" com o que veio da anamnese
  function preencher(mapa) {
    let algum = false;
    Object.entries(mapa).forEach(([chave, id]) => {
      const v = estado.sugestoes[chave], el = document.getElementById(id);
      if (v == null || !el) return;
      if (el.tagName === 'SELECT') {
        if (el.dataset.anaPreenchido === String(estado.alunoId)) return;
        const opt = [...el.options].find(o => o.value === String(v) || o.textContent === String(v));
        if (opt) { el.value = opt.value; algum = true; }
      } else if (!el.value) {
        el.value = v; algum = true;
      }
      el.dataset.anaPreenchido = String(estado.alunoId);
    });
    return algum;
  }

  window.Anamnese = { carregar, conflito, preencher, get estado() { return estado; } };
})();
