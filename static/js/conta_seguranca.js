// Cartão "Segurança da conta": trocar senha, verificação em duas etapas, sair dos outros aparelhos e acessos recentes.
// Uso: <section id="seg-conta"></section> + este script. Funciona no perfil do profissional e no painel do admin.
(function () {
  const raiz = document.getElementById('seg-conta');
  if (!raiz) return;

  const css = document.createElement('style');
  css.textContent = `
    .seg { display: grid; gap: 18px; }
    .seg-bloco { border-top: 1px dashed var(--app-line, #e2e8f0); padding-top: 18px; }
    .seg-bloco:first-of-type { border-top: 0; padding-top: 0; }
    .seg h2 { margin: 0 0 4px; font-size: 1.15rem; color: var(--app-ink, #0f172a); }
    .seg h3 { margin: 0 0 4px; font-size: .98rem; color: var(--app-ink, #0f172a); display: flex; align-items: center; gap: 8px; }
    .seg p.seg-sub { margin: 0 0 12px; font-size: .86rem; color: var(--app-muted, #64748b); line-height: 1.45; }
    .seg-campo { display: flex; flex-direction: column; gap: 5px; margin-bottom: 12px; }
    .seg-campo label { font-size: .82rem; font-weight: 700; color: var(--app-muted, #64748b); }
    .seg-campo input { padding: 12px 14px; border: 1px solid var(--app-line, #e2e8f0); border-radius: 12px; font: inherit; font-size: .95rem;
      background: var(--app-surface, #fff); color: var(--app-ink, #0f172a); outline: none; }
    .seg-campo input:focus { border-color: var(--app-accent, #84cc16); }
    .seg-codigo { letter-spacing: .3em; text-align: center; font-size: 1.1rem !important; max-width: 220px; }
    .seg-btns { display: flex; gap: 8px; flex-wrap: wrap; }
    .seg-btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; padding: 11px 16px; border-radius: 12px; border: 1px solid transparent;
      font: inherit; font-size: .9rem; font-weight: 700; cursor: pointer; background: var(--app-accent, #4d7c0f); color: #fff; }
    .seg-btn.claro { background: var(--app-surface-2, #f1f5f9); color: var(--app-ink, #0f172a); border-color: var(--app-line, #e2e8f0); }
    .seg-btn.perigo { background: transparent; color: var(--app-danger, #dc2626); border-color: var(--app-line, #e2e8f0); }
    .seg-btn:disabled { opacity: .6; cursor: default; }
    .seg-tag { font-size: .72rem; font-weight: 800; padding: 3px 9px; border-radius: 99px; background: var(--app-surface-2, #f1f5f9); color: var(--app-muted, #64748b); }
    .seg-tag.on { background: var(--app-accent-soft, #ecfccb); color: var(--app-accent-strong, #3f6212); }
    .seg-msg { font-size: .86rem; margin: 8px 0 0; min-height: 1em; }
    .seg-msg.erro { color: var(--app-danger, #dc2626); }
    .seg-msg.ok { color: var(--app-accent-strong, #3f6212); }
    .seg-qr { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; margin: 6px 0 14px; }
    .seg-qr-img { background: #fff; padding: 10px; border-radius: 12px; border: 1px solid var(--app-line, #e2e8f0); width: 200px; height: 200px; }
    .seg-qr-img img, .seg-qr-img canvas { width: 180px !important; height: 180px !important; }
    .seg-segredo { font-family: ui-monospace, monospace; font-size: .9rem; word-break: break-all; background: var(--app-surface-2, #f1f5f9);
      padding: 8px 10px; border-radius: 8px; color: var(--app-ink, #0f172a); }
    .seg-codigos { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; margin: 10px 0; padding: 12px; border-radius: 12px;
      background: var(--app-surface-2, #f1f5f9); font-family: ui-monospace, monospace; font-size: .95rem; color: var(--app-ink, #0f172a); max-width: 320px; }
    .seg-acessos { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
    .seg-acessos li { display: flex; gap: 10px; align-items: center; font-size: .85rem; color: var(--app-ink-2, #334155); padding: 8px 10px;
      border-radius: 10px; background: var(--app-surface-2, #f8fafc); }
    .seg-acessos li i { width: 18px; text-align: center; color: var(--app-accent-strong, #4d7c0f); }
    .seg-acessos li.falha i { color: var(--app-danger, #dc2626); }
    .seg-acessos small { margin-left: auto; color: var(--app-muted, #64748b); white-space: nowrap; }
  `;
  document.head.appendChild(css);

  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const locale = document.documentElement.lang || 'pt-BR';
  let dados = null;

  async function api(url, corpo) {
    const res = await fetch(url, corpo === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(d.erro || d.msg || 'Não foi possível concluir.');
    return d;
  }
  function msg(id, texto, ok) {
    const el = raiz.querySelector('#' + id);
    if (!el) return;
    el.textContent = texto || '';
    el.className = 'seg-msg ' + (ok ? 'ok' : 'erro');
  }
  async function enviando(btn, fn) {
    btn.disabled = true;
    try { await fn(); } finally { btn.disabled = false; }
  }

  async function carregar() {
    try { dados = await api('/api/conta/seguranca'); } catch (e) { raiz.hidden = true; return; }
    desenhar();
  }

  function desenhar() {
    const d = dados;
    raiz.innerHTML = `
      <div class="seg">
        <div><h2><i class="fa-solid fa-shield-halved"></i> Segurança da conta</h2></div>

        <div class="seg-bloco">
          <h3>${d.tem_senha ? 'Trocar senha' : 'Criar senha'}</h3>
          <p class="seg-sub">${d.tem_senha ? 'Ao trocar, os outros aparelhos saem da conta.' : 'Você entra com o Google. Se quiser, crie também uma senha para entrar com e-mail.'}</p>
          ${d.tem_senha ? `<div class="seg-campo"><label for="seg-atual">Senha atual</label><input id="seg-atual" type="password" autocomplete="current-password"></div>` : ''}
          <div class="seg-campo"><label for="seg-nova">Senha nova</label><input id="seg-nova" type="password" autocomplete="new-password" minlength="8"></div>
          <div class="seg-campo"><label for="seg-conf">Repita a senha nova</label><input id="seg-conf" type="password" autocomplete="new-password"></div>
          <button class="seg-btn" type="button" id="seg-salvar-senha">Salvar senha</button>
          <p class="seg-msg" id="seg-msg-senha"></p>
        </div>

        <div class="seg-bloco" id="seg-2fa"></div>

        <div class="seg-bloco">
          <h3>Aparelhos conectados</h3>
          <p class="seg-sub">Esqueceu a conta aberta em outro computador ou celular? Saia de todos, menos deste.</p>
          <button class="seg-btn claro" type="button" id="seg-sair-outros"><i class="fa-solid fa-right-from-bracket"></i> Sair dos outros aparelhos</button>
          <p class="seg-msg" id="seg-msg-sair"></p>
        </div>

        <div class="seg-bloco">
          <h3>Acessos recentes</h3>
          <p class="seg-sub">Não reconhece algum? Troque a senha agora.</p>
          <ul class="seg-acessos">${d.acessos.length ? d.acessos.map(a => `
            <li class="${a.ok ? '' : 'falha'}"><i class="fa-solid ${a.ok ? 'fa-check' : 'fa-xmark'}"></i>
              <span>${esc(a.aparelho_txt || '?')} · ${esc(a.ip || '')}${a.ok ? '' : ' · <b>tentativa errada</b>'}</span>
              <small>${new Date(a.quando).toLocaleString(locale, { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })}</small></li>`).join('')
            : '<li><span>Os próximos acessos aparecem aqui.</span></li>'}</ul>
        </div>
      </div>`;
    desenhar2fa();

    raiz.querySelector('#seg-salvar-senha').addEventListener('click', e => enviando(e.currentTarget, async () => {
      const nova = raiz.querySelector('#seg-nova').value, conf = raiz.querySelector('#seg-conf').value;
      const atual = raiz.querySelector('#seg-atual')?.value || '';
      if (nova.length < 8) return msg('seg-msg-senha', 'A senha nova precisa ter pelo menos 8 caracteres.');
      if (nova !== conf) return msg('seg-msg-senha', 'As senhas novas não conferem.');
      try {
        await api('/api/conta/senha', { atual, nova });
        ['seg-atual', 'seg-nova', 'seg-conf'].forEach(id => { const el = raiz.querySelector('#' + id); if (el) el.value = ''; });
        dados.tem_senha = true;
        msg('seg-msg-senha', 'Senha salva. Os outros aparelhos saíram da conta.', true);
      } catch (err) { msg('seg-msg-senha', err.message); }
    }));
    raiz.querySelector('#seg-sair-outros').addEventListener('click', e => enviando(e.currentTarget, async () => {
      try { await api('/api/conta/sair_outros', {}); msg('seg-msg-sair', 'Pronto: só este aparelho continua conectado.', true); }
      catch (err) { msg('seg-msg-sair', err.message); }
    }));
  }

  function desenhar2fa(estado) {
    const box = raiz.querySelector('#seg-2fa');
    const d = dados;
    const titulo = `<h3>Verificação em duas etapas <span class="seg-tag ${d.dois_fatores ? 'on' : ''}">${d.dois_fatores ? 'Ligada' : 'Desligada'}</span></h3>`;

    if (estado && estado.codigos) {
      box.innerHTML = `${titulo}
        <p class="seg-sub"><b>Guarde estes códigos de recuperação</b> em um lugar seguro. Cada um entra uma vez, se você perder o celular. Eles não aparecem de novo.</p>
        <div class="seg-codigos">${estado.codigos.map(c => `<span>${esc(c)}</span>`).join('')}</div>
        <div class="seg-btns"><button class="seg-btn claro" type="button" id="seg-copiar"><i class="fa-regular fa-copy"></i> Copiar</button>
        <button class="seg-btn" type="button" id="seg-guardei">Já guardei</button></div>`;
      box.querySelector('#seg-copiar').addEventListener('click', () => navigator.clipboard?.writeText(estado.codigos.join('\n')));
      box.querySelector('#seg-guardei').addEventListener('click', () => desenhar2fa());
      return;
    }

    if (estado && estado.configurando) {
      box.innerHTML = `${titulo}
        <p class="seg-sub">1. Abra um app autenticador (Google Authenticator, Microsoft Authenticator, 1Password…) e escaneie o código. 2. Digite os 6 números que aparecem.</p>
        <div class="seg-qr"><div class="seg-qr-img" id="seg-qr"></div>
          <div style="flex:1;min-width:200px"><p class="seg-sub" style="margin-bottom:6px">Não dá para escanear? Digite esta chave no app:</p>
          <div class="seg-segredo">${esc(estado.segredo)}</div></div></div>
        <div class="seg-campo"><label for="seg-cod-ativar">Código de 6 números</label><input id="seg-cod-ativar" class="seg-codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="000000"></div>
        <div class="seg-btns"><button class="seg-btn" type="button" id="seg-ativar">Ligar verificação</button>
        <button class="seg-btn claro" type="button" id="seg-cancelar">Cancelar</button></div>
        <p class="seg-msg" id="seg-msg-2fa"></p>`;
      desenharQr(box.querySelector('#seg-qr'), estado.uri);
      box.querySelector('#seg-cancelar').addEventListener('click', () => desenhar2fa());
      box.querySelector('#seg-ativar').addEventListener('click', e => enviando(e.currentTarget, async () => {
        try {
          const r = await api('/api/conta/2fa/ativar', { codigo: box.querySelector('#seg-cod-ativar').value });
          dados.dois_fatores = true; dados.codigos_restantes = r.codigos.length;
          desenhar2fa({ codigos: r.codigos });
        } catch (err) { msg('seg-msg-2fa', err.message); }
      }));
      box.querySelector('#seg-cod-ativar').focus();
      return;
    }

    if (!d.dois_fatores) {
      box.innerHTML = `${titulo}
        <p class="seg-sub">Além da senha, o login pede um código do app autenticador do seu celular. Mesmo que alguém descubra sua senha, não entra.</p>
        <button class="seg-btn" type="button" id="seg-ligar"><i class="fa-solid fa-mobile-screen"></i> Ligar verificação em duas etapas</button>
        <p class="seg-msg" id="seg-msg-2fa"></p>`;
      box.querySelector('#seg-ligar').addEventListener('click', e => enviando(e.currentTarget, async () => {
        try { const r = await api('/api/conta/2fa/iniciar', {}); desenhar2fa({ configurando: true, ...r }); }
        catch (err) { msg('seg-msg-2fa', err.message); }
      }));
      return;
    }

    box.innerHTML = `${titulo}
      <p class="seg-sub">Seu login pede o código do app autenticador. Códigos de recuperação restantes: <b>${Number(d.codigos_restantes)}</b>.</p>
      <div class="seg-campo"><label for="seg-cod">Para mudar, digite um código do app</label><input id="seg-cod" class="seg-codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="9" placeholder="000000"></div>
      <div class="seg-btns"><button class="seg-btn claro" type="button" id="seg-novos">Gerar códigos de recuperação novos</button>
      <button class="seg-btn perigo" type="button" id="seg-desligar">Desligar</button></div>
      <p class="seg-msg" id="seg-msg-2fa"></p>`;
    const codigo = () => box.querySelector('#seg-cod').value;
    box.querySelector('#seg-novos').addEventListener('click', e => enviando(e.currentTarget, async () => {
      try { const r = await api('/api/conta/2fa/novos_codigos', { codigo: codigo() }); dados.codigos_restantes = r.codigos.length; desenhar2fa({ codigos: r.codigos }); }
      catch (err) { msg('seg-msg-2fa', err.message); }
    }));
    box.querySelector('#seg-desligar').addEventListener('click', e => enviando(e.currentTarget, async () => {
      try { await api('/api/conta/2fa/desativar', { codigo: codigo() }); dados.dois_fatores = false; desenhar2fa(); }
      catch (err) { msg('seg-msg-2fa', err.message); }
    }));
  }

  // QR code gerado no próprio navegador: a chave secreta não sai para nenhum serviço de fora
  function desenharQr(el, uri) {
    const fazer = () => new window.QRCode(el, { text: uri, width: 180, height: 180, correctLevel: window.QRCode.CorrectLevel.M });
    if (window.QRCode) return fazer();
    const s = document.createElement('script');
    s.src = 'https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js';
    s.onload = fazer;
    s.onerror = () => { el.textContent = 'Use a chave ao lado.'; };
    document.head.appendChild(s);
  }

  carregar();
})();
