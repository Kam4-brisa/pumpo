// Ficha de saúde (anamnese + PAR-Q) preenchida pelo próprio aluno no app, em 4 etapas curtas.
// Cada etapa mostra só o que o Pumpo usa (gasto calórico, alertas, IA); o resto fica em "Mais detalhes (opcional)".
// Os campos e valores são os mesmos da anamnese do painel do profissional (rotas/anamnese.py).
(function () {
    const ETAPAS = [
        ['Você', 'fa-user', [
            ['nascimento', 'Data de nascimento', 'date'],
            ['sexo', 'Sexo biológico', ['Masculino', 'Feminino']],
            ['peso', 'Peso (kg)', 'number', 'Ex: 75'],
            ['altura', 'Altura (cm)', 'number', 'Ex: 170'],
            ['telefone', 'WhatsApp', 'tel', '(47) 99999-9999'],
        ], [
            ['profissao', 'Profissão', 'text', 'Ex: professora, motorista'],
            ['meta-peso', 'Peso que gostaria de ter (kg)', 'number', ''],
        ]],
        ['Saúde', 'fa-heart-pulse', [
            ['parq', 'PAR-Q', 'parq'],
            ['doencas', 'Tem alguma destas?', ['Nenhuma', 'Diabetes', 'Hipertensão', 'Cardiopatia', 'Hipotireoidismo', 'Hipertireoidismo', 'Osteoporose', 'Ansiedade/Depressão'], 'multi'],
            ['lesoes', 'Alguma dor, lesão ou limitação?', 'textarea', 'Ex: dor na lombar ao agachar. Deixe em branco se não tiver'],
            ['medicamentos', 'Remédios que usa', 'text', 'Deixe em branco se nenhum'],
        ], [
            ['cirurgias', 'Cirurgias', 'text', 'Ex: joelho em 2020'],
            ['sono', 'Como é seu sono?', [['Ótimo', 'Ótimo'], ['Bom', 'Bom'], ['Regular', 'Regular'], ['Ruim', 'Ruim, com insônia']]],
            ['horas-sono', 'Horas de sono por noite', 'number', 'Ex: 7'],
            ['stress', 'Nível de estresse (1 = baixo, 5 = muito alto)', ['1', '2', '3', '4', '5']],
            ['tabagismo', 'Fuma?', ['Não fuma', 'Fumante', 'Ex-fumante']],
            ['alcool', 'Bebida alcoólica', ['Nunca', 'Raramente (1x/mês)', 'Social (fins de semana)', 'Frequente (3x+/semana)']],
        ]],
        ['Treino', 'fa-dumbbell', [
            ['objetivo-principal', 'Objetivo principal', ['Emagrecimento / Perda de gordura', 'Hipertrofia / Ganho de massa', 'Definição muscular', 'Saúde e qualidade de vida', 'Performance esportiva', 'Reabilitação / Recuperação', 'Manutenção do peso']],
            ['freq', 'Quantas vezes por semana pode treinar?', ['1×/semana', '2×/semana', '3×/semana', '4×/semana', '5×/semana', '6×/semana', '7×/semana']],
            ['tempo-treino', 'Tempo por treino', ['30 min', '45 min', '60 min', '75 min', '90 min', '120+ min']],
            ['local', 'Onde vai treinar?', ['Academia', 'Em casa', 'Ao ar livre', 'Variado']],
            ['cond', 'Seu condicionamento hoje', [['1', 'Iniciante'], ['2', 'Básico'], ['3', 'Intermediário'], ['4', 'Avançado'], ['5', 'Atleta']]],
        ], [
            ['ativo', 'Faz atividade física hoje?', ['Sim', 'Não', 'Às vezes']],
            ['modalidades', 'O que já praticou', 'text', 'Ex: musculação, corrida, natação'],
            ['tempo-pratica', 'Há quanto tempo treina', 'text', 'Ex: 6 meses, nunca treinei'],
            ['prazo', 'Em quanto tempo', ['1 mês', '3 meses', '6 meses', '12 meses', 'Sem prazo definido']],
            ['comp', 'Quanto você está comprometido (1 a 5)', ['1', '2', '3', '4', '5']],
            ['motivacao', 'O que te motivou a começar?', 'textarea', 'Conte com suas palavras'],
        ]],
        ['Alimentação', 'fa-apple-whole', [
            ['refeicoes', 'Refeições por dia', ['1-2', '3', '4', '5', '6+']],
            ['intol', 'Alergias ou intolerâncias', ['Nenhuma', 'Lactose', 'Glúten', 'Amendoim', 'Frutos do Mar', 'Ovo', 'Soja'], 'multi'],
            ['restricoes', 'Restrições', 'text', 'Ex: vegetariano. Deixe em branco se nenhuma'],
        ], [
            ['nao-gosta', 'Alimentos que não gosta', 'text', 'Ex: fígado, brócolis'],
            ['favoritos', 'Alimentos favoritos', 'text', 'Ex: frango, banana'],
            ['suplementos', 'Usa suplementos?', ['Não', 'Sim — Proteína', 'Sim — Creatina', 'Sim — Multivitamínico', 'Sim — Vários']],
            ['lista-suplementos', 'Quais suplementos', 'text', 'Ex: whey, creatina'],
        ]],
    ];
    let valores = {}, perguntas = [], etapa = 0;

    async function iniciar() {
        let d;
        try { const r = await fetch(`/api/public/anamnese/${ALUNO_TOKEN}`); if (!r.ok) return; d = await r.json(); } catch { return; }
        valores = d.campos || {};
        perguntas = d.parq_perguntas || [];
        if (!d.pendente) return;
        const card = document.createElement('button');
        card.type = 'button';
        card.className = 'ana-convite';
        card.innerHTML = `<i class="fa-solid fa-notes-medical"></i><span><strong>Complete sua ficha de saúde</strong>
            <small>4 etapas rápidas, quase tudo é só tocar. Seu treinador usa para montar tudo com segurança.</small></span><i class="fa-solid fa-chevron-right"></i>`;
        card.onclick = abrir;
        const c = document.querySelector('.container');
        c.insertBefore(card, document.getElementById('tab-dieta'));
    }

    const valor = k => valores[k] ?? '';
    function campo([k, rotulo, tipo, extra]) {
        if (tipo === 'parq') {
            const r = valores.parq || {};
            return `<div class="ana-f ana-parq"><label>Perguntas de saúde (PAR-Q)</label>
                <p class="ana-parq-t">Um "Sim" não impede de treinar, mas seu treinador pode pedir liberação médica.</p>
                <button type="button" class="ana-todas" onclick="FichaSaude.parqNao()"><i class="fa-solid fa-check"></i> Não para todas</button>
                ${perguntas.map((q, i) => `<div class="ana-parq-q"><span>${i + 1}. ${esc(q)}</span><div class="ana-ops" data-k="parq.q${i + 1}">
                    ${['Não', 'Sim'].map(o => `<button type="button" class="ana-op ${r['q' + (i + 1)] === o ? 'on' : ''}" data-v="${o}">${o}</button>`).join('')}</div></div>`).join('')}</div>`;
        }
        if (Array.isArray(tipo)) {
            const multi = extra === 'multi', atual = valores[k];
            return `<div class="ana-f"><label>${rotulo}</label><div class="ana-ops ${multi ? 'multi' : ''}" data-k="${k}">
                ${tipo.map(o => { const [v, t] = Array.isArray(o) ? o : [o, o];
                    const on = multi ? (atual || []).includes(v) : String(atual) === v;
                    return `<button type="button" class="ana-op ${on ? 'on' : ''}" data-v="${esc(v)}">${esc(t)}</button>`; }).join('')}</div></div>`;
        }
        if (tipo === 'textarea') return `<div class="ana-f"><label for="ana-${k}">${rotulo}</label><textarea class="modal-input" id="ana-${k}" data-k="${k}" rows="2" placeholder="${esc(extra || '')}">${esc(valor(k))}</textarea></div>`;
        return `<div class="ana-f"><label for="ana-${k}">${rotulo}</label><input class="modal-input" id="ana-${k}" data-k="${k}" type="${tipo}" ${tipo === 'number' ? 'inputmode="decimal" step="0.1"' : ''} value="${esc(valor(k))}" placeholder="${esc(extra || '')}"></div>`;
    }

    function abrir() {
        let m = document.getElementById('modal-ana-aluno');
        if (!m) {
            m = document.createElement('div');
            m.id = 'modal-ana-aluno';
            m.className = 'modal-overlay';
            document.body.appendChild(m);
            m.addEventListener('click', e => {
                if (e.target === m) return fechar();
                const b = e.target.closest('.ana-op');
                if (!b) return;
                const grupo = b.parentElement;
                if (grupo.classList.contains('multi')) {
                    if (b.dataset.v === 'Nenhuma') grupo.querySelectorAll('.ana-op').forEach(x => x !== b && x.classList.remove('on'));
                    else grupo.querySelector('[data-v="Nenhuma"]')?.classList.remove('on');
                    b.classList.toggle('on');
                } else {
                    grupo.querySelectorAll('.ana-op').forEach(x => x.classList.toggle('on', x === b));
                }
            });
        }
        etapa = 0;
        m.innerHTML = `<div class="modal-box ana-box" role="dialog" aria-modal="true" aria-labelledby="ana-t">
            <button class="modal-close" onclick="FichaSaude.fechar()" aria-label="Fechar"><i class="fa-solid fa-xmark"></i></button>
            <h3 id="ana-t"><i class="fa-solid fa-notes-medical text-primary"></i> Ficha de saúde</h3>
            <p class="ana-intro">Só o seu treinador vê estas respostas. Preencha o que souber.</p>
            <div class="ana-passos" aria-hidden="true">${ETAPAS.map((_, i) => `<i data-i="${i}"></i>`).join('')}</div>
            ${ETAPAS.map(([t, ic, campos, mais], i) => `<section class="ana-sec" data-etapa="${i}" hidden>
                <h4><span>${i + 1}/${ETAPAS.length}</span><i class="fa-solid ${ic}"></i> ${t}</h4>
                ${campos.map(campo).join('')}
                <details class="ana-mais"><summary>Mais detalhes (opcional)</summary>${mais.map(campo).join('')}</details>
                ${i === ETAPAS.length - 1 ? `<label class="ana-decl"><input type="checkbox" id="ana-decl"> Declaro que as informações são verdadeiras e que vou avisar meu treinador se algo mudar.</label>` : ''}
            </section>`).join('')}
            <div class="ana-nav">
                <button class="btn btn-outline" id="ana-voltar" onclick="FichaSaude.passo(-1)"><i class="fa-solid fa-arrow-left"></i> Voltar</button>
                <button class="btn btn-primary" id="ana-seguir" onclick="FichaSaude.passo(1)">Continuar <i class="fa-solid fa-arrow-right"></i></button>
                <button class="btn btn-primary" id="ana-enviar" onclick="FichaSaude.enviar()" hidden><i class="fa-solid fa-paper-plane"></i> Enviar para meu treinador</button>
            </div>
        </div>`;
        mostrar();
        m.style.display = 'flex';
    }

    function mostrar() {
        const m = document.getElementById('modal-ana-aluno');
        m.querySelectorAll('.ana-sec').forEach(s => { s.hidden = +s.dataset.etapa !== etapa; });
        m.querySelectorAll('.ana-passos i').forEach(p => p.classList.toggle('on', +p.dataset.i <= etapa));
        const ultima = etapa === ETAPAS.length - 1;
        document.getElementById('ana-voltar').hidden = etapa === 0;
        document.getElementById('ana-seguir').hidden = ultima;
        document.getElementById('ana-enviar').hidden = !ultima;
        m.querySelector('.ana-box').scrollTop = 0;
    }

    // Etapa de saúde: o PAR-Q precisa estar todo respondido para seguir
    function parqFaltando() {
        const m = document.getElementById('modal-ana-aluno');
        return [...m.querySelectorAll('.ana-parq-q')].find(q => !q.querySelector('.ana-op.on'));
    }

    function passo(n) {
        if (n > 0 && ETAPAS[etapa][2].some(c => c[2] === 'parq')) {
            const falta = parqFaltando();
            if (falta) {
                falta.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return showToast('Responda todas as perguntas de saúde.', 'warning');
            }
        }
        etapa = Math.min(Math.max(etapa + n, 0), ETAPAS.length - 1);
        mostrar();
    }

    function parqNao() {
        document.querySelectorAll('#modal-ana-aluno .ana-parq-q .ana-op').forEach(b => b.classList.toggle('on', b.dataset.v === 'Não'));
    }

    function fechar() { const m = document.getElementById('modal-ana-aluno'); if (m) m.style.display = 'none'; }

    async function enviar() {
        const m = document.getElementById('modal-ana-aluno'), campos = { parq: {} };
        m.querySelectorAll('[data-k]').forEach(el => {
            const k = el.dataset.k;
            if (el.classList.contains('ana-ops')) {
                const on = [...el.querySelectorAll('.ana-op.on')].map(b => b.dataset.v);
                if (k.startsWith('parq.')) campos.parq[k.slice(5)] = on[0];
                else campos[k] = el.classList.contains('multi') ? on : (on[0] || '');
            } else campos[k] = el.value;
        });
        if (parqFaltando()) {
            etapa = ETAPAS.findIndex(e => e[2].some(c => c[2] === 'parq'));
            mostrar();
            return showToast('Responda todas as perguntas de saúde.', 'warning');
        }
        if (!document.getElementById('ana-decl').checked) return showToast('Confirme a declaração no final.', 'warning');
        const btn = document.getElementById('ana-enviar');
        btn.disabled = true;
        try {
            const r = await fetch('/api/public/anamnese', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ token: ALUNO_TOKEN, campos, declaracao: true }) });
            const d = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(d.erro);
            fechar();
            document.querySelector('.ana-convite')?.remove();
            showToast(d.parq_positivo ? 'Ficha enviada! Seu treinador vai conversar com você sobre as respostas de saúde.' : 'Ficha enviada! Obrigado.');
        } catch (e) {
            showToast(e.message || 'Não foi possível enviar. Tente de novo.', 'error');
        } finally { btn.disabled = false; }
    }

    window.FichaSaude = { abrir, fechar, enviar, passo, parqNao };
    iniciar();
})();
