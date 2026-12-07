// Aba Corrida do app do aluno: semana da planilha, registrar corrida e importar do relógio (Health Connect, só no app Android).
(function () {
    const CORES = { rodagem: '#16a34a', regenerativo: '#0891b2', longao: '#7c3aed', intervalado: '#e11d48', tempo: '#d97706',
                    fartlek: '#db2777', subida: '#9333ea', prova: '#dc2626', descanso: '#64748b' };
    const DIAS = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];
    let dados = { sessoes: [], corridas: [], semanas: [], tipos: {} };
    let semanaVista = 0;

    const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    const deIso = s => { const [a, m, d] = s.split('-').map(Number); return new Date(a, m - 1, d); };
    const segunda = d => { const x = new Date(d); x.setHours(0, 0, 0, 0); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x; };
    const km = n => (Math.round(n * 10) / 10).toLocaleString('pt-BR');
    const pace = (k, m) => { if (!k || !m) return ''; const s = Math.round(m * 60 / k); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
    const tempo = m => { if (!m) return ''; const t = Math.round(m * 60), h = Math.floor(t / 3600), mm = Math.floor(t % 3600 / 60), s = t % 60;
                         return h ? `${h}h${String(mm).padStart(2, '0')}` : `${mm}:${String(s).padStart(2, '0')}`; };

    // Health Connect só existe dentro do app Android (Capacitor)
    const saude = () => {
        const C = window.Capacitor;
        if (!C?.isNativePlatform?.() || C.getPlatform?.() !== 'android') return null;
        return C.Plugins?.HealthPlugin || C.registerPlugin?.('HealthPlugin') || null;
    };

    async function carregar() {
        try {
            const r = await fetch(`/api/public/corrida/${ALUNO_TOKEN}`);
            if (!r.ok) return;
            dados = await r.json();
        } catch { return; }
        const temAlgo = dados.sessoes.length || dados.corridas.length || saude();
        document.querySelector('.tab-btn[data-tab="corrida"]').hidden = !temAlgo;
        document.querySelector('.bottom-nav').classList.toggle('cinco', !!temAlgo);
        if (!temAlgo) return;
        if (semanaVista === 0) semanaVista = segunda(new Date()).getTime();
        render();
        if (saude() && localStorage.getItem('pumpo-hc') === '1') importar(true);
    }

    function render() {
        const ini = new Date(semanaVista), fim = new Date(ini); fim.setDate(fim.getDate() + 6);
        const hoje = iso(new Date());
        const daSemana = dados.sessoes.filter(s => s.data >= iso(ini) && s.data <= iso(fim));
        const feitas = dados.corridas.filter(c => c.data.slice(0, 10) >= iso(ini) && c.data.slice(0, 10) <= iso(fim));
        const plan = daSemana.reduce((t, s) => t + (s.distancia_km || 0), 0);
        const feito = feitas.reduce((t, c) => t + (c.distancia_km || 0), 0);
        const pct = plan ? Math.min(100, feito / plan * 100) : 0;
        const temPlanilha = dados.sessoes.length > 0;
        const primeira = temPlanilha ? segunda(deIso(dados.sessoes[0].data)).getTime() : semanaVista;
        const ultima = temPlanilha ? segunda(deIso(dados.sessoes[dados.sessoes.length - 1].data)).getTime() : semanaVista;
        const foco = daSemana[0]?.foco;

        let html = '';
        if (dados.planilha?.objetivo) html += `<div class="cr-objetivo"><i class="fa-solid fa-flag-checkered"></i> ${esc(dados.planilha.objetivo)}</div>`;

        html += `<div class="card-padrao cr-semana-box">
            <div class="cr-sem-nav">
                <button class="cr-seta" onclick="Corrida.semana(-1)" aria-label="Semana anterior" ${semanaVista <= limites(primeira, ultima)[0] ? 'disabled' : ''}><i class="fa-solid fa-chevron-left"></i></button>
                <div><strong>${daSemana[0] ? `Semana ${daSemana[0].semana}` : 'Esta semana'}${foco ? ` · ${esc(foco)}` : ''}</strong>
                    <small>${ini.getDate()}/${ini.getMonth() + 1} a ${fim.getDate()}/${fim.getMonth() + 1}</small></div>
                <button class="cr-seta" onclick="Corrida.semana(1)" aria-label="Próxima semana" ${semanaVista >= limites(primeira, ultima)[1] ? 'disabled' : ''}><i class="fa-solid fa-chevron-right"></i></button>
            </div>
            ${plan ? `<div class="cr-meta"><span><b>${km(feito)}</b> de ${km(plan)} km</span><span>${Math.round(pct)}%</span></div>
                <div class="cr-trilho"><i style="width:${pct}%"></i></div>` : ''}
            <div class="cr-dias">${DIAS.map((nome, d) => {
                const dia = new Date(ini); dia.setDate(dia.getDate() + d);
                const di = iso(dia);
                const sess = daSemana.filter(s => s.data === di);
                const corr = feitas.filter(c => c.data.slice(0, 10) === di);
                const descanso = sess.length && sess.every(s => s.tipo === 'descanso');
                const estado = corr.length ? 'feito' : di === hoje ? 'hoje' : (di < hoje && sess.length && !descanso ? 'perdido' : '');
                return `<div class="cr-dia ${estado} ${descanso ? 'descanso' : ''}">
                    <span class="cr-dia-nome">${nome}<small>${dia.getDate()}</small></span>
                    ${sess.length ? sess.map(s => `<button class="cr-sessao" style="--cor:${CORES[s.tipo] || CORES.rodagem}" onclick='Corrida.detalhe(${jarg(di)}, ${dados.sessoes.indexOf(s)})'>
                        <b>${esc(dados.tipos[s.tipo] || s.tipo)}</b>
                        ${s.distancia_km ? `<span>${km(s.distancia_km)} km</span>` : s.duracao_min ? `<span>${s.duracao_min} min</span>` : ''}
                        ${corr.length ? '<i class="fa-solid fa-circle-check"></i>' : ''}</button>`).join('')
                      : corr.length ? `<span class="cr-extra"><i class="fa-solid fa-circle-check"></i> ${km(corr.reduce((t, c) => t + (c.distancia_km || 0), 0))} km</span>` : '<span class="cr-livre">–</span>'}
                </div>`;
            }).join('')}</div>
        </div>`;

        const an = dados.analise;
        if (an && (an.previsoes.length || an.pace_30d)) {
            const tipos = { regenerativo: 'Regenerativo', rodagem: 'Rodagem', longao: 'Longão', tempo: 'Ritmo', intervalado: 'Intervalado' };
            html += `<div class="card-padrao"><div class="card-header tom-verde"><span><i class="fa-solid fa-gauge-high" style="margin-right:6px"></i>Seus números</span></div>
                <div class="evo-grid">
                    <div class="evo-box"><span>Média por semana</span><strong>${km(an.media_semanal)} <small style="font-size:.8rem">km</small></strong></div>
                    <div class="evo-box"><span>Pace (30 dias)</span><strong>${an.pace_30d || '–'}<small style="font-size:.8rem">/km</small></strong></div>
                </div>
                ${an.previsoes.length ? `<div class="cr-prev"><h4>Se você corresse hoje</h4>
                    ${an.previsoes.map(p => `<div><span>${esc(p.prova)}</span><b>${esc(p.tempo)}</b><small>${esc(p.pace)}/km</small></div>`).join('')}
                    <p>Estimativa pela sua melhor corrida recente.</p></div>` : ''}
                ${Object.keys(an.ritmos || {}).length ? `<div class="cr-prev"><h4>Seus ritmos de treino</h4>
                    ${Object.entries(tipos).filter(([k]) => an.ritmos[k]).map(([k, n]) => `<div><span><i class="cr-bolinha" style="background:${CORES[k]}"></i>${n}</span><b>${esc(an.ritmos[k])}</b><small>/km</small></div>`).join('')}</div>` : ''}
                ${an.eficiencia?.variacao_pct != null ? `<div class="cr-prev"><h4>Eficiência nas corridas leves</h4>
                    <p>${an.eficiencia.variacao_pct >= 0
                        ? `Subiu ${String(an.eficiencia.variacao_pct).replace('.', ',')}% nas últimas 3 semanas: você corre no mesmo ritmo com menos batimento.`
                        : `Caiu ${String(Math.abs(an.eficiencia.variacao_pct)).replace('.', ',')}% nas últimas 3 semanas: o mesmo ritmo está pedindo mais batimento. Durma bem e pegue leve se estiver cansado.`}</p></div>` : ''}
            </div>`;
        }

        if (!temPlanilha) html += `<div class="empty-state" style="padding:20px"><i class="fa-solid fa-person-running"></i><p>Seu treinador ainda não montou sua planilha de corrida. Você já pode registrar suas corridas.</p></div>`;

        const hc = saude();
        html += `<div class="cr-acoes">
            <button class="btn btn-primary" onclick="Corrida.abrirRegistro()"><i class="fa-solid fa-plus"></i> Registrar corrida</button>
            ${hc ? `<button class="btn btn-outline" id="cr-btn-importar" onclick="Corrida.importar()"><i class="fa-solid fa-stopwatch"></i> Importar do relógio</button>` : ''}
        </div>`;

        html += `<div class="card-padrao"><div class="card-header"><span><i class="fa-solid fa-clock-rotate-left"></i> Minhas corridas</span></div>
            ${dados.corridas.length ? dados.corridas.slice(0, 30).map(c => {
                const [, m, d] = c.data.slice(0, 10).split('-');
                const rel = c.fonte === 'relogio';
                const meta = [`${d}/${m}`, tempo(c.duracao_min), c.fc_media ? `${c.fc_media} bpm` : ''].filter(Boolean).join(' · ');
                return `<div class="cr-run">
                    <span class="cr-run-ico ${rel ? 'relogio' : ''}"><i class="fa-solid ${rel ? 'fa-stopwatch' : 'fa-person-running'}"></i></span>
                    <div class="cr-run-txt"><strong>${c.distancia_km ? km(c.distancia_km) + ' km' : tempo(c.duracao_min)}</strong><small>${esc(meta)}</small></div>
                    <div class="cr-run-pace">${pace(c.distancia_km, c.duracao_min) || '–'}<small>/km</small></div>
                    ${rel ? '' : `<button class="cr-apagar" onclick="Corrida.apagar(${c.id})" aria-label="Apagar corrida"><i class="fa-regular fa-trash-can"></i></button>`}
                </div>`;
            }).join('') : '<div class="empty-state" style="padding:24px"><p>Nenhuma corrida registrada ainda.</p></div>'}
        </div>`;
        document.getElementById('corrida-content').innerHTML = html;
    }

    function detalhe(dia, i) {
        const s = dados.sessoes[i];
        const d = deIso(dia);
        const ritmo = !s.pace && dados.analise?.ritmos?.[s.tipo];
        const partes = [s.distancia_km ? `${km(s.distancia_km)} km` : '', s.duracao_min ? `${s.duracao_min} min` : '', s.pace ? `pace ${s.pace}/km` : '', ritmo ? `seu ritmo: ${ritmo}/km` : ''].filter(Boolean);
        document.getElementById('cr-det-titulo').textContent = dados.tipos[s.tipo] || s.tipo;
        document.getElementById('cr-det-sub').textContent = d.toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' });
        document.getElementById('cr-det-corpo').innerHTML = (partes.length ? `<div class="cr-det-meta">${partes.map(p => `<span>${esc(p)}</span>`).join('')}</div>` : '')
            + (s.descricao ? `<div class="modal-body-gray">${escQuebras(s.descricao)}</div>` : '');
        const btn = document.getElementById('cr-det-registrar');
        btn.hidden = s.tipo === 'descanso' || dia > iso(new Date());
        btn.onclick = () => { fechar('modal-cr-detalhe'); abrirRegistro(dia, s); };
        document.getElementById('modal-cr-detalhe').style.display = 'flex';
    }

    function abrirRegistro(dia, sessao) {
        const f = id => document.getElementById(id);
        f('cr-data').value = dia || iso(new Date());
        f('cr-data').max = iso(new Date());
        f('cr-km').value = sessao?.distancia_km ?? '';
        f('cr-h').value = ''; f('cr-m').value = sessao?.duracao_min ?? ''; f('cr-s').value = '';
        f('cr-fc').value = ''; f('cr-pse').value = ''; f('cr-obs').value = '';
        atualizarPace();
        f('modal-cr-registro').style.display = 'flex';
    }

    function minutos() {
        const v = id => parseFloat(document.getElementById(id).value) || 0;
        return v('cr-h') * 60 + v('cr-m') + v('cr-s') / 60;
    }
    function atualizarPace() {
        const k = parseFloat(String(document.getElementById('cr-km').value).replace(',', '.'));
        const p = pace(k, minutos());
        document.getElementById('cr-pace').textContent = p ? `Pace: ${p}/km` : '';
    }

    async function salvarRegistro() {
        const btn = document.getElementById('cr-btn-salvar');
        const corpo = {
            token: ALUNO_TOKEN, data: document.getElementById('cr-data').value,
            distancia_km: String(document.getElementById('cr-km').value).replace(',', '.'), duracao_min: minutos() || null,
            fc_media: document.getElementById('cr-fc').value, pse: document.getElementById('cr-pse').value, obs: document.getElementById('cr-obs').value,
        };
        if (!parseFloat(corpo.distancia_km) && !corpo.duracao_min) return showToast('Preencha a distância ou o tempo.', 'warning');
        btn.disabled = true;
        try {
            const r = await fetch('/api/public/corrida/registrar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
            const d = await r.json();
            if (!r.ok) throw new Error(d.erro);
            fechar('modal-cr-registro');
            showToast('Corrida registrada! Seu treinador já pode ver.');
            await carregar();
        } catch (e) {
            showToast(e.message || 'Não foi possível salvar. Tente de novo.', 'error');
        } finally { btn.disabled = false; }
    }

    async function apagar(id) {
        if (!(await confirmarAluno('Apagar esta corrida?', 'Apagar', true))) return;
        try {
            await fetch('/api/public/corrida/apagar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: ALUNO_TOKEN, id }) });
            await carregar();
        } catch { showToast('Sem conexão.', 'error'); }
    }

    async function importar(silencioso = false) {
        const hc = saude();
        if (!hc) return;
        const btn = document.getElementById('cr-btn-importar');
        if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> Importando…'; }
        try {
            const { available } = await hc.isHealthAvailable();
            if (!available) {
                if (!silencioso) { showToast('Instale o Health Connect para ler as corridas do relógio.', 'info'); await hc.showHealthConnectInPlayStore(); }
                return;
            }
            const pedir = ['READ_WORKOUTS', 'READ_DISTANCE', 'READ_HEART_RATE'];
            const perm = silencioso ? await hc.checkHealthPermissions({ permissions: pedir }) : await hc.requestHealthPermissions({ permissions: pedir });
            const ok = !!perm.permissions?.READ_WORKOUTS;
            if (!ok) {
                if (!silencioso) showToast('Libere o acesso aos exercícios no Health Connect.', 'warning');
                return;
            }
            localStorage.setItem('pumpo-hc', '1');
            const fim = new Date(), ini = new Date(); ini.setDate(ini.getDate() - 30);
            const { workouts } = await hc.queryWorkouts({ startDate: ini.toISOString(), endDate: fim.toISOString(), includeHeartRate: true, includeRoute: false, includeSteps: false });
            const corridas = (workouts || []).filter(w => /RUNNING/.test(w.workoutType || '')).map(w => {
                const fc = (w.heartRate || []).map(h => h.bpm).filter(Boolean);
                const inicio = new Date(w.startDate);
                return {
                    id: w.id || `${w.sourceBundleId}-${w.startDate}`,
                    inicio: `${iso(inicio)}T${String(inicio.getHours()).padStart(2, '0')}:${String(inicio.getMinutes()).padStart(2, '0')}`,
                    duracao_min: (w.duration || 0) / 60, distancia_km: (w.distance || 0) / 1000,
                    fc_media: fc.length ? Math.round(fc.reduce((a, b) => a + b, 0) / fc.length) : null, origem: w.sourceBundleId,
                };
            });
            const r = await fetch('/api/public/corrida/importar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: ALUNO_TOKEN, corridas }) });
            const d = await r.json();
            if (d.novas) { showToast(d.novas === 1 ? '1 corrida nova importada do relógio.' : `${d.novas} corridas novas importadas do relógio.`); await carregar(); }
            else if (!silencioso) showToast(corridas.length ? 'Tudo em dia: nenhuma corrida nova.' : 'Nenhuma corrida nos últimos 30 dias no Health Connect.', 'info');
        } catch (e) {
            if (!silencioso) showToast('Não foi possível ler o Health Connect.', 'error');
        } finally {
            if (btn && document.body.contains(btn)) { btn.disabled = false; btn.innerHTML = '<i class="fa-solid fa-stopwatch"></i> Importar do relógio'; }
        }
    }

    function fechar(id) { document.getElementById(id).style.display = 'none'; }
    // Navega da 1ª semana da planilha (ou até 8 semanas atrás, pelo histórico) até a última
    function limites(primeira, ultima) {
        const atual = segunda(new Date()), antes = new Date(atual); antes.setDate(antes.getDate() - 56);
        return [Math.min(primeira, antes.getTime()), Math.max(ultima, atual.getTime())];
    }
    function semana(n) { const d = new Date(semanaVista); d.setDate(d.getDate() + 7 * n); semanaVista = segunda(d).getTime(); render(); }

    window.Corrida = { carregar, detalhe, abrirRegistro, salvarRegistro, apagar, importar, fechar, semana, atualizarPace };
    carregar();
})();
