// Calculadoras públicas (templates/pg_calc_*.html). As contas ficam no servidor (/api/public/calcular, rotas/avaliacao.py),
// as mesmas do painel: cada <form data-teste="..."> manda os campos pelo atributo name e recebe o resultado.
(function () {
  const local = () => (window.I18N && window.I18N.locale) || document.documentElement.lang || 'pt-BR';
  const num = (n, casas = 0) => Number(n).toLocaleString(local(), { minimumFractionDigits: casas, maximumFractionDigits: casas });
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const tr = t => (window.t ? window.t(t) : t);
  const fmt = (t, ...v) => tr(t).replace(/\{(\d)\}/g, (_, i) => v[i]);

  // o que aparece em cada resultado
  const MOSTRAR = {
    tmb: r => `<div class="grande">${num(r.valor)}<small>kcal/dia</small></div>
      <span class="classe">${esc(tr('Gasto calórico total do dia'))}</span>
      <div class="calc-res-grade">
        <div><small>${esc(tr('Metabolismo basal (TMB)'))}</small><b>${num(r.tmb)} kcal</b></div>
        <div><small>${esc(tr('Gasto com atividade'))}</small><b>${num(r.atividade)} kcal</b></div>
        <div><small>${esc(tr('Para emagrecer (−20%)'))}</small><b>${num(r.emagrecer)} kcal</b></div>
        <div><small>${esc(tr('Para ganhar massa (+10%)'))}</small><b>${num(r.ganhar)} kcal</b></div>
      </div>
      <p>${esc(tr('Estimativa pela fórmula de Mifflin-St Jeor. O gasto real varia de pessoa para pessoa: acompanhe o peso por 2 a 3 semanas e ajuste.'))}</p>`,
    bf: r => `<div class="grande">${num(r.valor, 1)}%<small>${esc(tr('de gordura'))}</small></div>
      <span class="classe">${esc(tr(r.classe))}</span>
      <div class="calc-res-grade">
        <div><small>${esc(tr('Massa gorda'))}</small><b>${num(r.massa_gorda, 1)} kg</b></div>
        <div><small>${esc(tr('Massa magra'))}</small><b>${num(r.massa_magra, 1)} kg</b></div>
      </div>`,
    imc: r => `<div class="grande">${num(r.valor, 1)}<small>IMC</small></div>
      <span class="classe">${esc(tr(r.classe))}</span>
      <p>${esc(fmt('Peso considerado saudável para essa altura: de {0} a {1} kg.', num(r.peso_min, 1), num(r.peso_max, 1)))}</p>`,
    cintura: r => `<div class="grande">${num(r.valor, 2)}<small>${esc(tr('cintura ÷ altura'))}</small></div>
      <span class="classe">${esc(tr(r.classe))}</span>
      <div class="calc-res-grade">
        <div><small>${esc(tr('Cintura ÷ quadril'))}</small><b>${num(r.rcq, 2)}</b> <small>${esc(tr(r.rcq_classe))}</small></div>
        <div><small>${esc(tr('Cintura saudável até'))}</small><b>${num(r.cintura_max)} cm</b></div>
      </div>`,
  };

  // sexo escolhido em cima vale para todas as calculadoras da página; troca os nomes das dobras do Pollock
  function aplicarSexo() {
    const s = document.querySelector('input[name="sexo"]:checked')?.value || 'M';
    document.querySelectorAll('[data-sexo]').forEach(el => { el.hidden = el.dataset.sexo !== s; });
    return s;
  }
  document.querySelectorAll('input[name="sexo"]').forEach(i => i.addEventListener('change', aplicarSexo));
  aplicarSexo();

  document.querySelectorAll('form[data-teste]').forEach(form => {
    form.addEventListener('submit', async e => {
      e.preventDefault();
      const teste = form.dataset.teste;
      const dados = { teste, sexo: aplicarSexo() };
      form.querySelectorAll('input[name]:not([type="radio"])').forEach(i => { dados[i.name] = i.value; i.classList.remove('erro'); });
      form.querySelectorAll('input[type="radio"]:checked').forEach(i => { dados[i.name] = i.value; });
      const vazio = [...form.querySelectorAll('input[name]:not([type="radio"])')].find(i => !i.value.trim());
      if (vazio) { vazio.classList.add('erro'); vazio.focus(); return; }
      const btn = form.querySelector('button[type="submit"]');
      btn.disabled = true;
      const res = form.querySelector('.calc-res');
      try {
        const r = await fetch('/api/public/calcular', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(dados) });
        const d = await r.json().catch(() => ({}));
        if (!r.ok) {
          const campo = d.campo && form.querySelector(`[name="${d.campo}"]`);
          if (campo) { campo.classList.add('erro'); campo.focus(); }
          res.hidden = false;
          res.innerHTML = `<p>${esc(tr(d.erro || 'Não foi possível calcular.'))}</p>`;
          return;
        }
        res.hidden = false;
        res.innerHTML = MOSTRAR[teste](d);
      } catch {
        res.hidden = false;
        res.innerHTML = `<p>${esc(tr('Sem conexão. Tente de novo.'))}</p>`;
      } finally {
        btn.disabled = false;
      }
    });
  });
})();
