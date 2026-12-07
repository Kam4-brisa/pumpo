// Pumpo: comportamento comum das telas internas (menu, avisos, atalhos)
(function () {
  const body = document.body;

  // ---------- Gaveta do menu (celular/tablet) ----------
  const toggles = document.querySelectorAll('[data-drawer-toggle]');
  const abrirMenu = aberto => {
    body.classList.toggle('drawer-open', aberto);
    toggles.forEach(b => b.setAttribute('aria-expanded', aberto));
    if (aberto) document.querySelector('.app-sidebar .app-nav-link')?.focus();
  };
  toggles.forEach(b => b.addEventListener('click', () => abrirMenu(!body.classList.contains('drawer-open'))));
  document.querySelectorAll('[data-drawer-close]').forEach(el => el.addEventListener('click', () => abrirMenu(false)));
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && body.classList.contains('drawer-open')) abrirMenu(false); });

  // ---------- Avisos ----------
  let caixa;
  const icones = { success: 'fa-circle-check', error: 'fa-circle-exclamation', info: 'fa-circle-info' };
  function appToast(msg, tipo = 'info', ms = 3800) {
    if (!caixa) {
      caixa = document.createElement('div');
      caixa.className = 'app-toasts';
      caixa.setAttribute('role', 'status');
      caixa.setAttribute('aria-live', 'polite');
      document.body.appendChild(caixa);
    }
    const t = document.createElement('div');
    t.className = 'app-toast ' + (icones[tipo] ? tipo : 'info');
    const i = document.createElement('i');
    i.className = 'fa-solid ' + (icones[tipo] || icones.info);
    const s = document.createElement('span');
    s.textContent = String(msg);
    t.append(i, s);
    caixa.appendChild(t);
    setTimeout(() => { t.classList.add('saindo'); setTimeout(() => t.remove(), 220); }, ms);
  }
  window.appToast = appToast;
  if (typeof window.showToast !== 'function') window.showToast = appToast;

  // alert() nativo trava a tela e parece erro do navegador. Vira aviso do próprio app.
  // Se a página recarregar logo depois, o aviso é mostrado de novo na página seguinte.
  const tipoPorTexto = m => /erro|falha|inválid|não foi|obrigat|limite/i.test(m) ? 'error' : (/sucesso|salv|guardad|criad|atualizad|✅/i.test(m) ? 'success' : 'info');
  window.alert = msg => {
    const texto = String(msg ?? '');
    appToast(texto, tipoPorTexto(texto));
    try { sessionStorage.setItem('pumpo-aviso', JSON.stringify({ texto, quando: Date.now() })); } catch {}
    setTimeout(() => { try { sessionStorage.removeItem('pumpo-aviso'); } catch {} }, 1500);
  };
  try {
    const pendente = JSON.parse(sessionStorage.getItem('pumpo-aviso') || 'null');
    if (pendente && Date.now() - pendente.quando < 4000) appToast(pendente.texto, tipoPorTexto(pendente.texto));
    sessionStorage.removeItem('pumpo-aviso');
  } catch {}

  // ---------- Diálogo do app (no lugar de confirm() e do aviso nativo de sair) ----------
  // appDialogo({ titulo, texto, icone, tom: 'perigo'|'aviso', ok, cancelar, lista, nota, perigo }) -> Promise<boolean>
  let dlgAberto = null;
  function appDialogo(o = {}) {
    if (dlgAberto) dlgAberto(false);
    return new Promise(resolve => {
      const antes = document.activeElement;
      const fundo = document.createElement('div');
      fundo.className = 'app-dlg';
      fundo.setAttribute('role', 'dialog');
      fundo.setAttribute('aria-modal', 'true');
      const card = document.createElement('div');
      card.className = 'app-dlg-card';
      const ico = document.createElement('div');
      ico.className = 'app-dlg-ico' + (o.tom ? ' ' + o.tom : '');
      ico.innerHTML = `<i class="fa-solid ${o.icone || 'fa-circle-question'}"></i>`;
      const h = document.createElement('h3');
      h.textContent = o.titulo || 'Tem certeza?';
      h.id = 'app-dlg-t';
      fundo.setAttribute('aria-labelledby', h.id);
      card.append(ico, h);
      if (o.texto) { const p = document.createElement('p'); p.textContent = o.texto; card.append(p); }
      if (o.lista) {
        const ul = document.createElement('ul');
        ul.className = 'app-dlg-lista';
        o.lista.forEach(t => { const li = document.createElement('li'); li.innerHTML = '<i class="fa-solid fa-check"></i>'; li.append(document.createTextNode(t)); ul.append(li); });
        card.append(ul);
      }
      if (o.nota) { const p = document.createElement('p'); p.className = 'app-dlg-nota'; p.textContent = o.nota; card.append(p); }
      const acoes = document.createElement('div');
      acoes.className = 'app-dlg-acoes';
      let btnNao = null;
      if (o.cancelar !== false) {
        btnNao = document.createElement('button');
        btnNao.type = 'button';
        btnNao.textContent = o.cancelar || 'Cancelar';
        acoes.append(btnNao);
      }
      // terceira escolha opcional (o.outro): o diálogo devolve 'outro' em vez de true/false
      let btnOutro = null;
      if (o.outro) {
        btnOutro = document.createElement('button');
        btnOutro.type = 'button';
        btnOutro.textContent = o.outro;
        acoes.append(btnOutro);
      }
      const btnSim = document.createElement('button');
      btnSim.type = 'button';
      btnSim.className = 'ok' + (o.perigo ? ' perigo' : '');
      btnSim.textContent = o.ok || 'Continuar';
      acoes.append(btnSim);
      card.append(acoes);
      fundo.append(card);
      document.body.append(fundo);

      const tecla = e => {
        if (e.key === 'Escape') { e.preventDefault(); fechar(false); }
        else if (e.key === 'Tab') { // foco preso no diálogo
          const b = [...acoes.querySelectorAll('button')];
          if (e.shiftKey && document.activeElement === b[0]) { e.preventDefault(); b[b.length - 1].focus(); }
          else if (!e.shiftKey && document.activeElement === b[b.length - 1]) { e.preventDefault(); b[0].focus(); }
        }
      };
      function fechar(v) {
        dlgAberto = null;
        document.removeEventListener('keydown', tecla, true);
        fundo.remove();
        antes?.focus?.();
        resolve(v);
      }
      dlgAberto = fechar;
      btnSim.onclick = () => fechar(true);
      if (btnNao) btnNao.onclick = () => fechar(false);
      if (btnOutro) btnOutro.onclick = () => fechar('outro');
      fundo.addEventListener('mousedown', e => { if (e.target === fundo) fechar(false); });
      document.addEventListener('keydown', tecla, true);
      (o.perigo && btnNao ? btnNao : btnSim).focus();
    });
  }
  window.appDialogo = appDialogo;
  window.appConfirmar = (texto, o = {}) => appDialogo({ texto, ...o });

  // ---------- Sair com alterações não salvas ----------
  // A página chama appProtegerSaida(() => dirty). Links internos abrem o diálogo do app;
  // fechar a aba ou recarregar ainda usa o aviso do navegador (o navegador não deixa trocar esse).
  let temAlteracao = () => false, liberado = false;
  window.appProtegerSaida = fn => { temAlteracao = fn; };
  window.addEventListener('beforeunload', e => { if (!liberado && temAlteracao()) { e.preventDefault(); e.returnValue = ''; } });
  async function sairSemSalvar() {
    return appDialogo({ titulo: 'Sair sem salvar?', texto: 'Você tem alterações que ainda não foram salvas. Se sair agora, elas se perdem.',
      icone: 'fa-triangle-exclamation', tom: 'aviso', ok: 'Sair sem salvar', cancelar: 'Continuar editando', perigo: true });
  }
  window.appNavegar = async url => {
    if (temAlteracao() && !(await sairSemSalvar())) return;
    liberado = true;
    location.href = url;
  };
  document.addEventListener('click', e => {
    const a = e.target.closest?.('a[href]');
    if (!a || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    if (a.target && a.target !== '_self' || a.hasAttribute('download')) return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin || (url.pathname === location.pathname && url.search === location.search && url.hash)) return;
    if (!temAlteracao()) return;
    e.preventDefault();
    window.appNavegar(url.href);
  });

  // ---------- Limite diário de IA atingido: convite para o plano pago ----------
  window.appLimiteIA = (limite, gratis) => {
    if (!gratis) {
      return appDialogo({ titulo: `Você usou as ${limite} gerações com IA de hoje`, texto: 'O limite renova amanhã. O que você já montou continua salvo.',
        icone: 'fa-wand-magic-sparkles', ok: 'Entendi', cancelar: false });
    }
    appDialogo({
      titulo: `Você usou as ${limite} gerações com IA de hoje`,
      texto: 'Nos planos pagos a IA monta muito mais dietas, fichas e resumos por dia.',
      icone: 'fa-wand-magic-sparkles', lista: ['150 gerações com IA por dia', 'Fotos de refeição com IA sem limite', 'PDFs com a sua logo'],
      nota: 'A partir de R$ 59/mês. Sem fidelidade.', ok: 'Ver planos', cancelar: 'Agora não',
    }).then(sim => {
      if (!sim) return;
      // com alteração na tela, abre em outra aba para não perder o rascunho
      if (temAlteracao()) window.open('/assinatura', '_blank');
      else { liberado = true; location.href = '/assinatura'; }
    });
  };

  // ---------- Rascunho com IA ao vivo ----------
  // Lê a resposta em NDJSON de /api/ia/*/rascunho e vai mostrando o que chega num painel logo depois de `depoisDe`.
  // Devolve o resultado final. Erro: lança Error com .dados (tem limite_ia quando o limite do dia acabou).
  window.appGerarAoVivo = async (url, corpo, depoisDe) => {
    const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
    if (!r.ok || !(r.headers.get('content-type') || '').includes('ndjson')) {
      const d = await r.json().catch(() => ({}));
      const e = new Error(d.erro || 'Não foi possível gerar agora. Tente de novo.');
      e.dados = d;
      throw e;
    }
    depoisDe.parentElement.querySelector('.ia-vivo')?.remove();
    const painel = document.createElement('div');
    painel.className = 'ia-vivo';
    painel.setAttribute('aria-live', 'polite');
    painel.innerHTML = '<div class="ia-vivo-status"><span class="ia-vivo-pulso" aria-hidden="true"></span><span></span></div><div class="ia-vivo-lista"></div>';
    depoisDe.after(painel);
    painel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    const status = painel.querySelector('.ia-vivo-status span:last-child');
    const lista = painel.querySelector('.ia-vivo-lista');
    const setStatus = t => { status.textContent = t; };
    setStatus('Lendo o pedido…');
    let grupo = null, fim = null, erro = null;
    const novoGrupo = nome => {
      grupo = document.createElement('div');
      grupo.className = 'ia-vivo-grupo';
      const b = document.createElement('b');
      b.textContent = nome;
      grupo.append(b, document.createElement('ul'));
      lista.append(grupo);
    };
    const evento = ev => {
      if (ev.t === 'pensando') { if (!grupo) setStatus('A IA está planejando…'); }
      else if (ev.t === 'grupo') { novoGrupo(ev.nome); setStatus(`Montando ${ev.nome}…`); }
      else if (ev.t === 'foco' && grupo && ev.nome) {
        const s = document.createElement('small'); s.textContent = ev.nome; grupo.querySelector('b').after(s);
      } else if (ev.t === 'item') {
        if (!grupo) novoGrupo('…');
        const li = document.createElement('li'); li.textContent = ev.nome; grupo.querySelector('ul').append(li);
      } else if (ev.t === 'fim') fim = ev;
      else if (ev.t === 'erro') erro = ev.erro;
      lista.scrollTop = lista.scrollHeight;
    };
    const leitor = r.body.getReader(), dec = new TextDecoder();
    let resto = '';
    for (;;) {
      const { value, done } = await leitor.read();
      if (done) break;
      resto += dec.decode(value, { stream: true });
      const linhas = resto.split('\n');
      resto = linhas.pop();
      linhas.forEach(l => { if (l.trim()) try { evento(JSON.parse(l)); } catch {} });
    }
    if (resto.trim()) try { evento(JSON.parse(resto)); } catch {}
    if (!fim) {
      painel.remove();
      throw new Error(erro || 'A conexão caiu antes de terminar. Tente de novo.');
    }
    setStatus('Pronto!');
    painel.classList.add('pronto');
    setTimeout(() => painel.remove(), 400);
    return fim;
  };

  // ---------- Selo de feedbacks não lidos no menu ----------
  const selo = document.querySelector('[data-feedback-badge]');
  window.atualizarSeloFeedback = n => {
    if (!selo) return;
    selo.hidden = !(n > 0);
    selo.textContent = n > 99 ? '99+' : n;
  };
  if (selo && !window.PUMPO_PAINEL) {
    fetch('/api/org/checkins').then(r => r.ok ? r.json() : []).then(lista => {
      if (Array.isArray(lista)) window.atualizarSeloFeedback(lista.filter(c => c.status_leitura === 0).length);
    }).catch(() => {});
  }

  // ---------- Links de seção dentro do painel (/org_panel#treinos) ----------
  document.querySelectorAll('.app-nav-link[data-section]').forEach(a => a.addEventListener('click', e => {
    if (location.pathname !== '/org_panel' || typeof window.irParaSecao !== 'function') return;
    e.preventDefault();
    window.irParaSecao(a.dataset.section);
    abrirMenu(false);
  }));
})();
