// Dados do relógio (Health Connect): cartão usado no app do aluno e na evolução do aluno no painel.
// No app Android do aluno também sincroniza: lê os últimos 30 dias do Health Connect e manda o resumo de cada dia.
(function () {
    const PEDIR = ['READ_STEPS', 'READ_ACTIVE_CALORIES', 'READ_WORKOUTS', 'READ_HEART_RATE'];
    const DIAS = 30;

    const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    const escH = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const num = n => Math.round(n).toLocaleString('pt-BR');

    // Health Connect só existe dentro do app Android (Capacitor)
    function plugin() {
        const C = window.Capacitor;
        if (!C?.isNativePlatform?.() || C.getPlatform?.() !== 'android') return null;
        return C.Plugins?.HealthPlugin || C.registerPlugin?.('HealthPlugin') || null;
    }

    function estilo() {
        if (document.getElementById('sd-estilo')) return;
        const s = document.createElement('style');
        s.id = 'sd-estilo';
        s.textContent = `
        .sd-kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
        @media (min-width: 640px) { .sd-kpis.largo { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
        .sd-kpi { border: 1px solid color-mix(in srgb, currentColor 12%, transparent); border-radius: 14px; padding: 12px; min-width: 0; }
        .sd-kpi span { display: block; font-size: .72rem; font-weight: 700; opacity: .6; text-transform: uppercase; letter-spacing: .3px; }
        .sd-kpi strong { display: block; font-size: 1.35rem; font-weight: 800; margin-top: 4px; }
        .sd-kpi small { font-size: .75rem; font-weight: 600; opacity: .6; }
        .sd-titulo { font-size: .72rem; font-weight: 700; opacity: .6; text-transform: uppercase; letter-spacing: .3px; margin: 16px 0 8px; }
        .sd-barras { display: flex; align-items: flex-end; gap: 4px; height: 110px; }
        .sd-barra { flex: 1; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; height: 100%; min-width: 0; }
        .sd-barra i { width: 100%; max-width: 22px; border-radius: 5px 5px 2px 2px; background: var(--primary, var(--app-accent, #4d7c0f)); min-height: 2px; }
        .sd-barra.vazio i { background: color-mix(in srgb, currentColor 12%, transparent); }
        .sd-barra small { font-size: .62rem; opacity: .55; margin-top: 4px; }
        .sd-ex { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; padding: 8px 0; border-top: 1px solid color-mix(in srgb, currentColor 10%, transparent); }
        .sd-ex strong { font-size: .88rem; font-weight: 700; }
        .sd-ex small { font-size: .75rem; opacity: .6; text-align: right; }
        .sd-rodape { font-size: .75rem; opacity: .6; margin-top: 12px; }
        .sd-vazio { text-align: center; padding: 8px 4px; }
        .sd-vazio p { font-size: .88rem; opacity: .75; margin: 0 0 12px; line-height: 1.45; }`;
        document.head.appendChild(s);
    }

    function atualizado(isoStr) {
        if (!isoStr) return '';
        const d = new Date(isoStr);
        const hora = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
        if (iso(d) === iso(new Date())) return `<span>Atualizado hoje às ${hora}.</span>`;
        return `<span>Atualizado em ${d.getDate()}/${d.getMonth() + 1} às ${hora}.</span>`;
    }

    // Conteúdo do cartão a partir de { dias: [{dia, passos, calorias, exercicio_min, fc_media}], sincronizado_em }
    function html(dados, opcoes = {}) {
        estilo();
        const porDia = Object.fromEntries((dados.dias || []).map(d => [d.dia, d]));
        const ultimos = n => Array.from({ length: n }, (_, i) => { const d = new Date(); d.setDate(d.getDate() - (n - 1 - i)); return d; });
        const sem = ultimos(7).map(d => porDia[iso(d)]).filter(Boolean);
        const media = campo => { const v = sem.map(d => d[campo]).filter(x => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
        const exSemana = sem.reduce((t, d) => t + (d.exercicio_min || 0), 0);
        const fcs = sem.map(d => d.fc_media).filter(Boolean);
        const passos = media('passos'), cal = media('calorias');

        const kpi = (rot, val, un) => `<div class="sd-kpi"><span>${rot}</span><strong>${val}${val !== '–' && un ? ` <small>${un}</small>` : ''}</strong></div>`;
        let h = `<div class="sd-kpis ${opcoes.largo ? 'largo' : ''}">
            ${kpi('Passos por dia', passos != null ? num(passos) : '–', '')}
            ${kpi('Calorias ativas', cal != null ? num(cal) : '–', 'kcal/dia')}
            ${kpi('Exercício na semana', sem.length ? num(exSemana) : '–', 'min')}
            ${kpi('Batimentos no exercício', fcs.length ? num(fcs.reduce((a, b) => a + b, 0) / fcs.length) : '–', 'bpm')}
        </div>`;

        const dias14 = ultimos(14);
        const max = Math.max(1, ...dias14.map(d => porDia[iso(d)]?.passos || 0));
        h += `<div class="sd-titulo">Passos nos últimos 14 dias</div><div class="sd-barras">${dias14.map(d => {
            const p = porDia[iso(d)]?.passos || 0;
            return `<div class="sd-barra ${p ? '' : 'vazio'}" title="${d.getDate()}/${d.getMonth() + 1}: ${num(p)} passos"><i style="height:${Math.max(2, p / max * 100)}%"></i><small>${d.getDate()}</small></div>`;
        }).join('')}</div>`;
        const ex = (dados.exercicios || []).slice(0, opcoes.largo ? 8 : 5);
        if (ex.length) h += `<div class="sd-titulo">Exercícios do relógio</div>${ex.map(e => {
            const d = new Date(e.inicio.replace(' ', 'T'));
            const meta = [`${d.getDate()}/${d.getMonth() + 1}`, `${Math.round(e.duracao_min)} min`, e.distancia_km ? `${(Math.round(e.distancia_km * 10) / 10).toLocaleString('pt-BR')} km` : '',
                          e.fc_media ? `${e.fc_media} bpm` : '', e.calorias ? `${num(e.calorias)} kcal` : ''].filter(Boolean).join(' · ');
            return `<div class="sd-ex"><strong>${escH(e.tipo)}</strong><small>${meta}</small></div>`;
        }).join('')}`;
        h += `<p class="sd-rodape"><span>Média dos últimos 7 dias.</span> ${atualizado(dados.sincronizado_em)}</p>`;
        return h;
    }

    // ---------------------------------------------------------------- app do aluno
    let dadosAluno = null;

    async function carregarAluno() {
        const el = document.getElementById('saude-content');
        if (!el || typeof ALUNO_TOKEN === 'undefined') return;
        try {
            const r = await fetch(`/api/public/saude/${ALUNO_TOKEN}`);
            if (r.ok) dadosAluno = await r.json();
        } catch { /* sem conexão: mostra o que der */ }
        desenharAluno();
        if (plugin() && localStorage.getItem('pumpo-hc-saude') === '1') sincronizar(true);
    }

    function desenharAluno() {
        const el = document.getElementById('saude-content');
        const temDados = !!dadosAluno?.dias?.length;
        const hc = plugin();
        if (!temDados && !hc) { el.innerHTML = ''; return; }
        const conectado = localStorage.getItem('pumpo-hc-saude') === '1';
        const botao = hc ? `<button class="btn ${temDados ? 'btn-outline' : 'btn-primary'} btn-block" id="sd-btn" onclick="Saude.sincronizar()" style="margin-top:14px">
            <i class="fa-solid fa-rotate"></i> ${conectado ? 'Atualizar agora' : 'Conectar relógio'}</button>` : '';
        const corpo = temDados ? html(dadosAluno) + botao
            : `<div class="sd-vazio"><p>Conecte o Health Connect para trazer passos, calorias e batimentos do seu relógio. Seu treinador também vai ver.</p>${botao}</div>`;
        el.innerHTML = `<div class="card-padrao">
            <div class="card-header tom-verde"><span><i class="fa-solid fa-heart-pulse" style="margin-right:6px"></i>Dados do relógio</span></div>
            <div style="padding:16px">${corpo}</div></div>`;
    }

    async function sincronizar(silencioso = false) {
        const hc = plugin();
        if (!hc) return;
        const btn = document.getElementById('sd-btn');
        if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Lendo o relógio…'; }
        try {
            const { available } = await hc.isHealthAvailable();
            if (!available) {
                if (!silencioso) { showToast('Instale o Health Connect para ler os dados do relógio.', 'info'); await hc.showHealthConnectInPlayStore(); }
                return;
            }
            const perm = silencioso ? await hc.checkHealthPermissions({ permissions: PEDIR }) : await hc.requestHealthPermissions({ permissions: PEDIR });
            const ok = new Set(Object.entries(perm.permissions || {}).filter(([, v]) => v).map(([k]) => k));
            if (!ok.size) {
                if (!silencioso) showToast('Libere o acesso no Health Connect para ver os dados do relógio.', 'warning');
                return;
            }
            localStorage.setItem('pumpo-hc-saude', '1');

            const ini = new Date(); ini.setHours(0, 0, 0, 0); ini.setDate(ini.getDate() - (DIAS - 1));
            const fim = new Date();
            const periodo = { startDate: ini.toISOString(), endDate: fim.toISOString() };
            const dias = {}, exercicios = [];
            const dia = k => (dias[k] ??= { dia: k });

            const porDia = async (dataType, campo) => {
                const { aggregatedData } = await hc.queryAggregated({ ...periodo, dataType, bucket: 'day' });
                (aggregatedData || []).forEach(a => { if (a.value) dia(iso(new Date(a.startDate)))[campo] = Math.round(a.value); });
            };
            if (ok.has('READ_STEPS')) await porDia('steps', 'passos');
            if (ok.has('READ_ACTIVE_CALORIES')) await porDia('active-calories', 'calorias');
            if (ok.has('READ_WORKOUTS')) {
                const { workouts } = await hc.queryWorkouts({ ...periodo, includeHeartRate: ok.has('READ_HEART_RATE'), includeRoute: false, includeSteps: false });
                const bpm = {};
                (workouts || []).forEach(w => {
                    const inicio = new Date(w.startDate);
                    const d = dia(iso(inicio));
                    const fc = (w.heartRate || []).map(h => h.bpm).filter(Boolean);
                    d.exercicio_min = (d.exercicio_min || 0) + (w.duration || 0) / 60;
                    (bpm[d.dia] ??= []).push(...fc);
                    exercicios.push({
                        id: w.id || `${w.sourceBundleId}-${w.startDate}`, tipo: w.workoutType,
                        inicio: `${iso(inicio)}T${String(inicio.getHours()).padStart(2, '0')}:${String(inicio.getMinutes()).padStart(2, '0')}`,
                        duracao_min: (w.duration || 0) / 60, calorias: w.calories || null, distancia_km: w.distance ? w.distance / 1000 : null,
                        fc_media: fc.length ? Math.round(fc.reduce((a, b) => a + b, 0) / fc.length) : null, fc_max: fc.length ? Math.max(...fc) : null,
                        origem: w.sourceBundleId,
                    });
                });
                Object.entries(bpm).forEach(([k, v]) => { if (v.length) dias[k].fc_media = Math.round(v.reduce((a, b) => a + b, 0) / v.length); });
            }

            const r = await fetch('/api/public/saude/importar', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ token: ALUNO_TOKEN, dias: Object.values(dias), exercicios }) });
            if (!r.ok) throw new Error();
            const r2 = await fetch(`/api/public/saude/${ALUNO_TOKEN}`);
            if (r2.ok) dadosAluno = await r2.json();
            if (!silencioso) showToast(Object.keys(dias).length ? 'Dados do relógio atualizados.' : 'O Health Connect ainda não tem dados dos últimos 30 dias.', Object.keys(dias).length ? 'success' : 'info');
        } catch {
            if (!silencioso) showToast('Não foi possível ler o Health Connect.', 'error');
        } finally {
            desenharAluno();
        }
    }

    window.Saude = { html, sincronizar, carregarAluno };
    if (document.getElementById('saude-content')) {
        carregarAluno();
        // Voltou para o app já aberto: sincroniza de novo, no máximo a cada 5 minutos
        let ultima = Date.now();
        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState !== 'visible' || !plugin() || localStorage.getItem('pumpo-hc-saude') !== '1') return;
            if (Date.now() - ultima < 5 * 60 * 1000) return;
            ultima = Date.now();
            sincronizar(true);
        });
    }
})();
