// Texto vindo do banco ou da IA sempre passa por esc() antes de ir para o HTML
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const escQuebras = v => esc(v).replace(/\n/g, '<br>');
// Só aceita links http(s); bloqueia javascript: e afins
const jarg = v => esc(JSON.stringify(v ?? ''));  // argumento seguro dentro de onclick="..."
const urlSegura = v => /^https?:\/\//i.test(String(v || '')) ? esc(v) : '#';

// ==========================================
// VARIÁVEIS GLOBAIS E ESTADO
// ==========================================
let dadosGlobais = {};
let macroChartInstance = null;
let currentImageB64 = "";
let timerInterval, tempoRestante = 0;
let globalTimerInterval, tempoGlobalSegundos = 0;
let todosParceiros = [];
let treino_series_completas = 0;
let treino_series_total = 0;

// ==========================================
// UTILITÁRIOS: TOASTS E CORES
// ==========================================
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    const icons = {
        success: '<i class="fa-solid fa-circle-check text-success"></i>',
        error:   '<i class="fa-solid fa-circle-exclamation text-danger"></i>',
        info:    '<i class="fa-solid fa-circle-info text-primary"></i>',
        warning: '<i class="fa-solid fa-triangle-exclamation" style="color:var(--warning)"></i>'
    };
    toast.innerHTML = `${icons[type] || icons.info} <span>${esc(message)}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
        toast.classList.add('leaving');
        toast.addEventListener('animationend', () => toast.remove(), { once: true });
    }, 3500);
}

function setPrimaryColorAdaptive(hexColor) {
    if (!hexColor) return;
    document.documentElement.style.setProperty('--primary', hexColor);
    const hex = hexColor.replace('#', '');
    const r = parseInt(hex.substr(0,2),16), g = parseInt(hex.substr(2,2),16), b = parseInt(hex.substr(4,2),16);
    const textColor = ((r*299 + g*587 + b*114)/1000 >= 128) ? '#0f172a' : '#ffffff';
    document.documentElement.style.setProperty('--text-on-primary', textColor);
}

function getSkeletonHTML(tipo) {
    const card = (content) => `<div class="sk-card">${content}</div>`;
    if (tipo === 'dieta') return [
        card('<div class="skeleton sk-title"></div><div class="skeleton sk-text"></div><div class="skeleton sk-text short"></div>'),
        card('<div class="skeleton sk-title"></div><div class="skeleton sk-text"></div>')
    ].join('');
    if (tipo === 'treino') return [1,2,3,4].map(() => card('<div class="skeleton sk-text" style="height:18px; width:50%; margin-bottom:8px;"></div><div class="skeleton sk-text short"></div>')).join('');
    return `<div class="skeleton sk-text"></div>`;
}

// ==========================================
// CARREGAMENTO DE DADOS
// ==========================================
function configurarHeader() {
    const h = new Date().getHours();
    const s = h >= 5 && h < 12 ? "Bom dia" : h >= 12 && h < 18 ? "Boa tarde" : "Boa noite";
    document.getElementById('greeting-text').innerText = s;
    document.getElementById('header-date').innerText = new Date().toLocaleDateString('pt-BR', { weekday: 'short', day: 'numeric', month: 'short' });
}

async function carregarDados() {
    configurarHeader();
    document.getElementById('dieta-content').innerHTML = getSkeletonHTML('dieta');
    document.getElementById('workout-cards-container').innerHTML = `<div class="sk-card"><div class="skeleton sk-text"></div></div>`.repeat(4);
    document.getElementById('evolucao-content').innerHTML = getSkeletonHTML('dieta');

    try {
        const res = await fetch(`/api/public/aluno_data/${ALUNO_TOKEN}`);
        if (!res.ok) throw new Error("Erro de servidor");
        dadosGlobais = JSON.parse(await res.text()) || {};

        const nome = String(dadosGlobais.nome || "Aluno").trim();
        document.getElementById('header-name').innerText = nome.split(/\s+/)[0];
        document.getElementById('hdr-avatar').innerText = nome.charAt(0).toUpperCase();
        if (dadosGlobais.cor_primaria) setPrimaryColorAdaptive(dadosGlobais.cor_primaria);

        renderizarDieta();
        renderizarListaCompras();
        prepararAbaTreino();
        renderizarEvolucao();

        let pAgua = dadosGlobais.peso_inicial || 70;
        if (dadosGlobais.evolucao?.length) pAgua = dadosGlobais.evolucao[dadosGlobais.evolucao.length - 1].peso || pAgua;
        document.getElementById('water-goal').innerText = Math.round(pAgua * 35);
        updateWaterUI();

    } catch (e) {
        document.getElementById('dieta-content').innerHTML = `<div class="empty-state"><i class="fa-solid fa-wifi-slash"></i><p>Sem conexão. Tente novamente.</p></div>`;
    }
}

function switchTab(id, btn) {
    const secao = document.getElementById('tab-' + id);
    if (!secao) return;
    document.querySelectorAll('.view-section').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.tabs > .tab-btn').forEach(b => { b.classList.remove('active'); b.setAttribute('aria-selected', 'false'); });
    secao.classList.add('active');
    btn = btn || document.querySelector(`.tabs > .tab-btn[data-tab="${id}"]`);
    if (btn) { btn.classList.add('active'); btn.setAttribute('aria-selected', 'true'); }
    window.scrollTo({ top: 0, behavior: 'smooth' });
    try { sessionStorage.setItem('aba-aluno', id); } catch (e) {}
    if (id === 'compras' && todosParceiros.length === 0) carregarLojasParceiras();
}

// ==========================================
// MÓDULO: DIETA E LISTA DE COMPRAS
// ==========================================
function renderizarDieta() {
    const divDieta = document.getElementById('dieta-content');
    const dieta = dadosGlobais.dieta;
    if (!dieta?.refeicoes?.length) {
        divDieta.innerHTML = `<div class="empty-state"><i class="fa-solid fa-bowl-food"></i><p>Plano alimentar ainda não prescrito.</p></div>`;
        document.getElementById('macros-card').style.display = 'none';
        return;
    }

    let html = "";
    let totP = 0, totC = 0, totG = 0, totKcal = 0;
    const temMacrosGlobais = dieta.macros?.kcal > 0;

    if (temMacrosGlobais) {
        totP = parseFloat(dieta.macros.p) || 0; totC = parseFloat(dieta.macros.c) || 0;
        totG = parseFloat(dieta.macros.g) || 0; totKcal = parseFloat(dieta.macros.kcal) || 0;
    }

    dieta.refeicoes.forEach(ref => {
        html += `<div class="card-padrao"><div class="card-header"><span><i class="fa-solid fa-utensils text-primary" style="margin-right:6px;"></i>${esc(ref.titulo || "Refeição")}</span><span class="meal-time-badge">⏰ ${esc(ref.horario || "--:--")}</span></div>`;
        (ref.alimentos || []).forEach(ali => {
            const qtd = ali.quantidade || ali.gramas || "--", unit = (ali.unidade || "g") + (ali.medida && ali.gramas ? ` (${ali.gramas} g)` : "");

            const calInfo = ali.calorias ? `<span class="food-cal">🔥 ${parseFloat(ali.calorias).toFixed(0)} kcal</span>` : '';
            let macrosBadges = '';
            if (ali.proteina) macrosBadges += `<span class="food-macro-badge p">P ${parseFloat(ali.proteina).toFixed(0)}g</span>`;
            if (ali.carboidrato) macrosBadges += `<span class="food-macro-badge c">C ${parseFloat(ali.carboidrato).toFixed(0)}g</span>`;
            if (ali.gordura) macrosBadges += `<span class="food-macro-badge g">G ${parseFloat(ali.gordura).toFixed(0)}g</span>`;
            const macrosRow = macrosBadges ? `<div class="food-macro-row">${macrosBadges}</div>` : '';

            html += `<div class="food-item">
                        <div style="min-width:0; flex:1;"><span class="food-name">${esc(ali.nome || "Alimento")}</span>${calInfo}${macrosRow}</div>
                        <div class="food-actions"><span class="food-qty">${esc(qtd)} ${esc(unit)}</span><button class="btn-swap" onclick="sugerirSubst(${jarg(ali.nome || 'Alimento')}, ${jarg(String(ali.quantidade || ali.gramas || ''))}, ${jarg(ali.medida || '')}, ${jarg(qtd + ' ' + (ali.unidade || 'g'))})"><i class="fa-solid fa-rotate" style="font-size:0.8rem;"></i></button></div>
                     </div>`;
            if (!temMacrosGlobais) {
                totP += parseFloat(ali.proteina) || 0; totC += parseFloat(ali.carboidrato) || 0;
                totG += parseFloat(ali.gordura) || 0; totKcal += parseFloat(ali.calorias) || 0;
            }
        });
        html += `</div>`;
    });

    if (dieta.suplementos) html += `<div class="card-padrao"><div class="card-header"><span>💊 Suplementação</span></div><div style="padding:16px 18px; font-size:0.9rem; line-height:1.7; color:#475569; white-space:pre-wrap;">${esc(dieta.suplementos)}</div></div>`;
    divDieta.innerHTML = html;

    document.getElementById('macros-card').style.display = 'block';
    document.getElementById('macro-p-val').innerText = totP.toFixed(0) + 'g';
    document.getElementById('macro-c-val').innerText = totC.toFixed(0) + 'g';
    document.getElementById('macro-g-val').innerText = totG.toFixed(0) + 'g';
    document.getElementById('macro-kcal-val').innerText = totKcal.toFixed(0);

    const ctx = document.getElementById('macroChart').getContext('2d');
    if (macroChartInstance) macroChartInstance.destroy();
    macroChartInstance = new Chart(ctx, { type: 'doughnut', data: { labels: ['Proteína', 'Carbo', 'Gordura'], datasets: [{ data: [totP, totC, totG], backgroundColor: ['#ef4444','#0ea5e9','#f59e0b'], borderWidth: 0 }] }, options: { cutout: '75%', plugins: { legend: { display: false }, tooltip: { enabled: false } } } });
}

function renderizarListaCompras() {
    const divCompras = document.getElementById('compras-content');
    if (!dadosGlobais.dieta?.refeicoes) return divCompras.innerHTML = `<div class="empty-state"><i class="fa-solid fa-cart-shopping"></i><p>A lista será gerada automaticamente.</p></div>`;

    const lista = {};
    dadosGlobais.dieta.refeicoes.forEach(ref => {
        (ref.alimentos || []).forEach(ali => {
            // medida caseira (colher, fatia...) vira grama na lista de compras
            const nome = ali.nome, qtd = ali.medida && ali.gramas ? ali.gramas : parseFloat(ali.quantidade || ali.gramas) || 0,
                  unidade = ali.medida && ali.gramas ? "g" : ali.unidade || "g";
            if (nome && qtd > 0) {
                const chave = `${nome}_${unidade}`;
                if (!lista[chave]) lista[chave] = { nome, qtdDiaria: 0, unidade };
                lista[chave].qtdDiaria += qtd;
            }
        });
    });

    const calc = Object.values(lista).map(item => {
        let q = item.qtdDiaria * 7, u = item.unidade;
        if (u === 'g' && q >= 1000) { q = (q / 1000).toFixed(2); u = 'kg'; }
        else if (u === 'ml' && q >= 1000) { q = (q / 1000).toFixed(2); u = 'L'; }
        else { q = parseFloat(q).toFixed(u === 'g' ? 0 : 1); }
        return { nome: item.nome, total: `${q} ${u}` };
    }).sort((a, b) => a.nome.localeCompare(b.nome));

    if (calc.length > 0) {
        document.getElementById('compras-actions').style.display = 'block';
        let html = `<div class="card-padrao"><div class="card-header"><span><i class="fa-solid fa-cart-shopping text-primary" style="margin-right:6px;"></i>Para 7 Dias</span><span class="text-muted font-0-85">${calc.length} itens</span></div>`;
        calc.forEach(c => html += `<div class="food-item"><span class="food-name">${esc(c.nome)}</span><span class="food-qty compra-qtd">${c.total}</span></div>`);
        divCompras.innerHTML = html + `</div>`;
        window.listaComprasAtual = calc.map(c => `- ${esc(c.nome)}: ${c.total}`).join('\n');
    } else { divCompras.innerHTML = `<div class="empty-state"><i class="fa-solid fa-cart-shopping"></i><p>Nenhum alimento na dieta.</p></div>`; }
}

function compartilharListaCompras() {
    const texto = `🛒 *Minha Lista de Compras (Pumpo)*\n\n${window.listaComprasAtual}`;
    if (navigator.share) navigator.share({ title: 'Lista', text: texto }).catch(() => {});
    else navigator.clipboard.writeText(texto).then(() => showToast('Lista copiada!', 'success'));
}

function alternarAbaCompras(aba) {
    ['lista','loja'].forEach(a => document.getElementById(`btn-compras-${a}`).classList.toggle('active', a === aba));
    document.getElementById('compras-content').style.display = aba === 'lista' ? 'block' : 'none';
    document.getElementById('compras-actions').style.display = aba === 'lista' && window.listaComprasAtual ? 'block' : 'none';
    document.getElementById('loja-content').style.display = aba === 'loja' ? 'block' : 'none';
}

async function carregarLojasParceiras() {
    try {
        const res = await fetch('/api/public/parceiros');
        if (res.ok) {
            todosParceiros = await res.json();
            const categorias = [...new Set(todosParceiros.map(p => p.categoria))];
            let html = `<div class="filtro-chip active" onclick="filtrarLoja('Todos', this)">Todas</div>`;
            categorias.forEach(cat => { if (cat) html += `<div class="filtro-chip" onclick="filtrarLoja(${jarg(cat)}, this)">${esc(cat)}</div>`; });
            document.getElementById('loja-filtros').innerHTML = html;
            filtrarLoja('Todos');
        }
    } catch(e) {}
}
function filtrarLoja(categoria, btnElement) {
    if (btnElement) { document.querySelectorAll('.filtro-chip').forEach(b => b.classList.remove('active')); btnElement.classList.add('active'); }
    const filtrados = categoria === 'Todos' ? todosParceiros : todosParceiros.filter(p => p.categoria === categoria);
    const grid = document.getElementById('loja-grid');
    if (!filtrados.length) { grid.innerHTML = '<div class="empty-state" style="grid-column:1/-1;"><i class="fa-solid fa-box-open"></i><p>Sem produtos nesta categoria.</p></div>'; return; }
    grid.innerHTML = filtrados.map(p => `
        <div class="produto-card">
            <img src="${urlSegura(p.imagem) === '#' ? 'https://placehold.co/150' : urlSegura(p.imagem)}" class="produto-img" onerror="this.src='https://placehold.co/150'">
            <span class="produto-loja">${esc(p.loja)}</span><div class="produto-titulo">${esc(p.titulo)}</div><div class="produto-preco">${esc(p.preco || '-')}</div>
            <a href="${urlSegura(p.link)}" target="_blank" rel="noopener" class="btn btn-success btn-block" style="padding:10px; font-size:0.88rem;">Comprar</a>
        </div>
    `).join('');
}

// ==========================================
// MÓDULO: TREINO (COM CAPTURA DE DADOS DE DESEMPENHO)
// ==========================================
function mostrarProximasAulas() {
    const box = document.getElementById('proximas-aulas');
    const aulas = dadosGlobais.proximas_aulas || [];
    if (!box) return;
    box.hidden = !aulas.length;
    const dia = d => new Date(d + 'T12:00').toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit' });
    box.innerHTML = aulas.length ? `<i class="fa-regular fa-calendar-check"></i><div><strong>Próxima aula: ${esc(dia(aulas[0].data))} às ${esc(aulas[0].hora)}</strong>
        ${aulas.length > 1 ? `<span>Depois: ${aulas.slice(1).map(a => esc(dia(a.data)) + ' ' + esc(a.hora)).join(', ')}</span>` : ''}</div>` : '';
}

function prepararAbaTreino() {
    mostrarProximasAulas();
    const container = document.getElementById('workout-cards-container');
    if (!dadosGlobais.treino?.ficha?.length) return container.innerHTML = '<p class="text-muted font-0-85 px-5" style="grid-column:1/-1;">Nenhuma ficha de treino registrada.</p>';
    const proximo = proximoTreinoDoRodizio(dadosGlobais.treino.ficha, dadosGlobais.historico_treinos || []);
    let html = '';
    dadosGlobais.treino.ficha.forEach((t, idx) => {
        html += `<div class="workout-card${idx === proximo ? ' proximo' : ''}" onclick="selecionarTreino('${idx}', this)">${idx === proximo ? '<span class="badge-proximo">Próximo</span>' : ''}<h4>${esc(t.titulo || 'Treino')}</h4><p>${esc(t.foco || ((t.exercicios || []).length + ' exercícios'))}</p></div>`;
    });
    html += `<div class="workout-card rest" onclick="selecionarTreino('descanso', this)"><h4>😴 Descanso</h4><p>Recuperação</p></div>`;
    container.innerHTML = html;
    // Rodízio: já deixa escolhido o próximo da sequência (o aluno pode trocar)
    if (proximo >= 0) selecionarTreino(String(proximo), container.children[proximo]);
}
// Próximo treino da sequência (A → B → C → A): o que vem depois do último feito que tem o nome de um treino da ficha.
// Sem histórico, começa pelo primeiro. Com nomes repetidos na ficha não dá para saber a ordem: devolve -1.
function proximoTreinoDoRodizio(ficha, historico) {
    const nomes = ficha.map(t => String(t.titulo || 'Treino').trim().toLowerCase());
    if (!nomes.length || new Set(nomes).size !== nomes.length) return -1;
    for (let i = historico.length - 1; i >= 0; i--) {
        const k = nomes.indexOf(String(historico[i].treino_nome || '').trim().toLowerCase());
        if (k >= 0) return (k + 1) % nomes.length;
    }
    return 0;
}

function selecionarTreino(val, elemento) {
    document.querySelectorAll('.workout-card').forEach(c => c.classList.remove('active'));
    elemento.classList.add('active');
    clearInterval(globalTimerInterval); fecharCronometro();
    document.getElementById('box-progresso-treino').style.display = 'none';
    document.getElementById('treino-content').innerHTML = '';
    document.getElementById('btn-finalizar-treino-box').style.display = 'none';
    document.getElementById('workout-cards-container').dataset.selected = val;
    document.getElementById('bloco-iniciar-treino').style.display = val !== "descanso" ? 'block' : 'none';
    document.getElementById('btn-descanso-box').style.display = val === "descanso" ? 'block' : 'none';
}

function cardExercicio(ex, exIdx) {
    let html = '';
    {
        if (ex.tipo === 'cardio') {
            const meta = [ex.series && `${esc(ex.series)} min`, ex.reps && `${esc(ex.reps)} km`, ex.rest && esc(ex.rest)].filter(Boolean).join(' · ');
            html += `<div class="exercise-card cardio-card" data-tipo="cardio">
                <div class="flex-between" style="margin-bottom:12px;">
                    <div style="flex:1; min-width:0;"><div style="display:flex; align-items:center; gap:6px; margin-bottom:4px;"><span class="exercise-number">${exIdx + 1}</span><h4 class="m-0 ex-nome" style="font-size:0.98rem; font-weight:800; color:var(--dark);">${esc(ex.nome || "Cardio")}</h4></div>
                    <div><span class="exercise-tag reps"><i class="fa-solid fa-person-running"></i> ${meta || 'Cardio'}</span>${ex.tecnica || ex.tech ? `<span class="exercise-tag special">${esc(ex.tecnica || ex.tech)}</span>` : ''}</div></div>
                    ${ex.video ? `<button class="btn-swap" style="width:38px; height:38px; background:#f7fee7; border-color:#d9f99d; margin-left:10px;" onclick="verExecucao(${jarg(ex.nome || 'Cardio')}, ${jarg(ex.video)})" title="Ver vídeo"><i class="fa-solid fa-play text-primary" style="font-size:0.75rem;"></i></button>` : ''}
                </div>
                <div class="set-row cardio-row">
                    <input type="number" placeholder="min" class="set-input cardio-min" inputmode="decimal" aria-label="Tempo em minutos">
                    <input type="number" placeholder="km" class="set-input cardio-km" inputmode="decimal" aria-label="Distância em km">
                    <input type="number" placeholder="FC média" class="set-input cardio-fc" inputmode="numeric" aria-label="Frequência cardíaca média">
                    <button class="btn btn-check-set" onclick="toggleSet(this, '0')"><i class="fa-solid fa-check"></i></button>
                </div>
            </div>`;
            return html;
        }
        if (ex.tipo === 'tempo') return cardTempo(ex, exIdx);
        const s = Math.min(parseInt((ex.series || "1").toString().match(/\d+/) || 1), 20);
        let tags = `<span class="exercise-tag reps">🎯 ${esc(ex.reps || '-')}</span>`;
        if (ex.rest && ex.rest !== '0') tags += `<span class="exercise-tag rest">⏳ ${esc(ex.rest)}</span>`;
        if (ex.tecnica || ex.tech) tags += `<span class="exercise-tag special">${esc(ex.tecnica || ex.tech)}</span>`;

        let ultima = (dadosGlobais.ultimas_cargas || {})[(ex.nome || "Exercício").trim()];
        if (ultima && ultima.tipo === 'tempo') ultima = null;
        const drops = ex.tipo === 'forca' || !ex.tipo ? Math.max(0, Math.min(3, parseInt(ex.drop) || 0)) : 0;
        if (drops) tags += `<span class="exercise-tag special"><i class="fa-solid fa-arrow-trend-down"></i> Drop-set ×${drops}</span>`;
        let rows = '';
        for (let i = 1; i <= s; i++) {
            rows += `<div class="set-row" id="set-${exIdx}-${i}">
                        <span class="set-num">${i}</span>
                        <input type="number" placeholder="${ultima ? esc(String(ultima.carga)) : 'kg'}" class="set-input carga-input" inputmode="decimal">
                        <input type="number" placeholder="${ultima ? esc(String(ultima.reps)) : 'reps'}" class="set-input reps-input" inputmode="numeric">
                        <button class="btn btn-check-set" onclick="toggleSet(this, ${jarg(String(ex.rest || '0'))})"><i class="fa-solid fa-check"></i></button>
                     </div>`;
            for (let d = 1; d <= drops; d++) rows += linhaDrop(d, ex.rest);
        }
        html += `<div class="exercise-card" data-recorde="${ultima && ultima.recorde ? parseFloat(ultima.recorde) || 0 : 0}"${usaBarraOlimpica(ex.nome) ? ' data-barra="20"' : ''}>
                    <div class="flex-between" style="margin-bottom:12px;">
                        <div style="flex:1; min-width:0;"><div style="display:flex; align-items:center; gap:6px; margin-bottom:4px;"><span class="exercise-number">${exIdx + 1}</span><h4 class="m-0 ex-nome" style="font-size:0.98rem; font-weight:800; color:var(--dark); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${esc(ex.nome || "Exercício")}</h4></div><div>${tags}</div></div>
                        <button class="btn-swap" style="width:38px; height:38px; background:#f7fee7; border-color:#d9f99d; margin-left:10px;" onclick="verExecucao(${jarg(ex.nome || 'Exercício')}, ${jarg(ex.video || '')})" title="Ver execução"><i class="fa-solid fa-play text-primary" style="font-size:0.75rem;"></i></button>
                    </div>
                    <div style="display:flex; gap:6px; padding-bottom:8px; border-bottom:1px solid #f3f6f9; margin-bottom:4px;">
                        <span class="set-num"></span><span style="flex:1; font-size:0.7rem; font-weight:800; color:#94a3b8; text-align:center; text-transform:uppercase;">Carga</span><span style="flex:1; font-size:0.7rem; font-weight:800; color:#94a3b8; text-align:center; text-transform:uppercase;">Reps</span><span style="width:40px;"></span>
                    </div>
                    ${ultima ? `<p class="ultima-carga"><i class="fa-solid fa-clock-rotate-left"></i> Última vez: <b>${esc(String(ultima.carga))} kg × ${esc(String(ultima.reps))}</b>${ultima.recorde ? ` <span>Recorde ${esc(String(ultima.recorde))} kg</span>` : ''}</p>` : ''}
                    ${rows}
                    ${usaBarraOlimpica(ex.nome) ? '<p class="anilhas" hidden></p>' : ''}
                 </div>`;
    }
    return html;
}


// registro = treino feito antes (no papel): sem cronômetros, com dia, hora e duração informados
let modoRegistro = false;
function ligarCronometroGeral() {
    clearInterval(globalTimerInterval);
    globalTimerInterval = setInterval(() => { tempoGlobalSegundos++; document.getElementById('global-timer-display').innerText = formatarTempo(tempoGlobalSegundos); }, 1000);
}
function iniciarTreinoOficial(registro = false) {
    const val = document.getElementById('workout-cards-container').dataset.selected;
    document.getElementById('bloco-iniciar-treino').style.display = 'none';
    modoRegistro = registro === true;
    clearInterval(globalTimerInterval);
    tempoGlobalSegundos = 0;
    document.getElementById('global-timer-display').innerText = "00:00";
    document.querySelector('.global-workout-timer').hidden = modoRegistro;
    if (!modoRegistro) ligarCronometroGeral();

    const treino = dadosGlobais.treino.ficha[val];
    document.getElementById('treino-ativo-titulo').innerText = treino.titulo || "Treino";
    document.getElementById('treino-ativo-foco').innerText = treino.foco || "";

    // Bi-set/tri-set: exercícios ligados pelo personal (junto = feito em sequência com o próximo) ficam num bloco
    const exs = treino.exercicios || [];
    const seguido = i => exs[i] && exs[i].junto === true && exs[i].tipo !== 'cardio' && exs[i + 1] && exs[i + 1].tipo !== 'cardio';
    let html = '', noBloco = false;
    exs.forEach((ex, exIdx) => {
        if (!noBloco && seguido(exIdx)) {
            let n = 2;
            while (seguido(exIdx + n - 1)) n++;
            const nome = n === 2 ? 'Bi-set' : n === 3 ? 'Tri-set' : 'Circuito';
            html += `<div class="combo"><p class="combo-cab"><i class="fa-solid fa-link"></i> <b>${nome}</b> <span>Uma série de cada, em sequência. Descanse no fim da volta.</span></p>`;
            noBloco = true;
        }
        html += cardExercicio(ex, exIdx);
        if (noBloco && !seguido(exIdx)) { html += '</div>'; noBloco = false; }
    });

    if (modoRegistro) html = caixaRegistro() + html;
    document.getElementById('treino-content').innerHTML = html;
    document.getElementById('box-progresso-treino').style.display = 'block';
    document.getElementById('btn-finalizar-treino-box').style.display = 'block';
    updateTreinoProgress();
    document.querySelectorAll('#treino-content .drop-row').forEach(sugerirDrops);
    ligarArrasteSeries();
}

// ---------- Registrar treino feito antes e corrigir treino salvo ----------
const DIAS_REGISTRO_ATRAS = 365;
function dataLocalISO(d) { return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; }
function caixaRegistro() {
    const hoje = new Date(), min = new Date(hoje.getTime() - DIAS_REGISTRO_ATRAS * 864e5);
    return `<div class="card-padrao registro-box">
        <p class="registro-titulo"><i class="fa-regular fa-calendar-plus"></i> Registrar treino feito antes</p>
        <div class="registro-campos">
            <div><label class="input-label" for="registro-dia">Dia</label><input type="date" id="registro-dia" class="modal-input" value="${dataLocalISO(hoje)}" min="${dataLocalISO(min)}" max="${dataLocalISO(hoje)}"></div>
            <div><label class="input-label" for="registro-hora">Hora</label><input type="time" id="registro-hora" class="modal-input" value="08:00"></div>
            <div><label class="input-label" for="registro-duracao">Duração</label><input type="number" id="registro-duracao" class="modal-input" inputmode="numeric" min="0" max="600" placeholder="min" aria-label="Duração em minutos"></div>
        </div>
        <p class="registro-dica">Marque as séries que você fez, com carga e repetições.</p>
    </div>`;
}
// 'AAAA-MM-DD HH:MM' se o dia e a hora forem válidos (passado, até 1 ano), senão null
function lerDataRegistro(dia = document.getElementById('registro-dia')?.value, hora = document.getElementById('registro-hora')?.value || '00:00') {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(dia || '') || !/^\d{2}:\d{2}$/.test(hora)) return null;
    const d = new Date(`${dia}T${hora}`);
    if (isNaN(d) || d > new Date() || Date.now() - d.getTime() > DIAS_REGISTRO_ATRAS * 864e5) return null;
    return `${dia} ${hora}`;
}

async function editarTreinoSalvo(id) {
    let t;
    try {
        const r = await fetch(`/api/public/treino_detalhe/${encodeURIComponent(ALUNO_TOKEN)}/${Number(id)}`);
        t = await r.json();
        if (!r.ok) throw new Error(t.erro);
    } catch (e) { return showToast('Não foi possível abrir o treino.', 'error'); }
    const [dia, hora] = String(t.data || '').split(' ');
    const linhaForca = s => `<div class="et-serie${s.drop ? ' et-drop' : ''}" data-tipo="${s.drop ? 'drop' : 'forca'}">
            <span class="set-num">${s.drop ? '<i class="fa-solid fa-turn-down"></i>' : ''}</span>
            <input type="number" class="set-input et-carga" inputmode="decimal" min="0" max="1000" aria-label="Carga (kg)" value="${Number(s.carga) || ''}" placeholder="kg">
            <input type="number" class="set-input et-reps" inputmode="numeric" min="0" max="500" aria-label="Repetições" value="${Number(s.reps) || ''}" placeholder="reps">
            <button type="button" class="et-remover" aria-label="Remover série"><i class="fa-solid fa-xmark"></i></button></div>`;
    const linhaTempo = s => `<div class="et-serie" data-tipo="tempo"><span class="set-num"></span>
            <input type="number" class="set-input et-seg" inputmode="numeric" min="0" max="3600" aria-label="Segundos" value="${Number(s.segundos) || ''}" placeholder="seg">
            <input type="number" class="set-input et-carga" inputmode="decimal" min="0" max="1000" aria-label="Carga extra" value="${Number(s.carga) || ''}" placeholder="kg">
            <button type="button" class="et-remover" aria-label="Remover série"><i class="fa-solid fa-xmark"></i></button></div>`;
    const blocoEx = ex => {
        let corpo;
        if (ex.tipo === 'cardio') corpo = `<div class="et-serie" data-tipo="cardio">
            <input type="number" class="set-input et-min" inputmode="decimal" min="0" max="600" aria-label="Tempo em minutos" value="${Number(ex.duracao_min) || ''}" placeholder="min">
            <input type="number" class="set-input et-km" inputmode="decimal" min="0" max="300" aria-label="Distância em km" value="${Number(ex.distancia_km) || ''}" placeholder="km">
            <input type="number" class="set-input et-fc" inputmode="numeric" min="0" max="240" aria-label="Frequência cardíaca média" value="${Number(ex.fc_media) || ''}" placeholder="FC média"></div>`;
        else corpo = ex.series.map(ex.tipo === 'tempo' ? linhaTempo : linhaForca).join('');
        return `<div class="et-ex" data-tipo="${ex.tipo === 'cardio' || ex.tipo === 'tempo' ? ex.tipo : 'forca'}"><strong class="et-nome"></strong>${corpo}</div>`;
    };
    const fundo = document.createElement('div');
    fundo.className = 'modal-overlay';
    fundo.style.display = 'flex';
    fundo.innerHTML = `<div class="modal-box modal-editar-treino" role="dialog" aria-modal="true" aria-labelledby="et-titulo">
        <button type="button" class="modal-close" data-fechar aria-label="Fechar"><i class="fa-solid fa-xmark"></i></button>
        <h3 id="et-titulo">Corrigir treino</h3>
        <p class="et-sub"></p>
        <div class="registro-campos">
            <div><label class="input-label" for="et-dia">Dia</label><input type="date" id="et-dia" class="modal-input" max="${dataLocalISO(new Date())}" min="${dataLocalISO(new Date(Date.now() - DIAS_REGISTRO_ATRAS * 864e5))}"></div>
            <div><label class="input-label" for="et-hora">Hora</label><input type="time" id="et-hora" class="modal-input"></div>
            <div><label class="input-label" for="et-duracao">Duração</label><input type="number" id="et-duracao" class="modal-input" inputmode="numeric" min="0" max="600" placeholder="min" aria-label="Duração em minutos"></div>
        </div>
        <div class="et-lista">${t.exercicios.map(blocoEx).join('')}</div>
        <div style="display:flex; gap:10px; margin-top:16px"><button type="button" class="btn btn-outline" style="flex:1" data-fechar>Cancelar</button>
        <button type="button" class="btn btn-primary" style="flex:1" data-salvar>Salvar</button></div></div>`;
    // textos que vêm do banco entram por propriedade, nunca montados no HTML
    fundo.querySelector('.et-sub').textContent = t.treino_nome || '';
    fundo.querySelectorAll('.et-nome').forEach((el, i) => { el.textContent = t.exercicios[i].exercicio; });
    fundo.querySelector('#et-dia').value = dia || '';
    fundo.querySelector('#et-hora').value = (hora || '').slice(0, 5);
    fundo.querySelector('#et-duracao').value = t.duracao_minutos ?? '';
    const fechar = () => { fundo.remove(); document.removeEventListener('keydown', tecla); };
    const tecla = e => { if (e.key === 'Escape') fechar(); };
    fundo.addEventListener('click', async e => {
        if (e.target === fundo || e.target.closest('[data-fechar]')) return fechar();
        const rem = e.target.closest('.et-remover');
        if (rem) {
            const linha = rem.closest('.et-serie');
            // a série leva junto as quedas do drop-set dela
            if (linha.dataset.tipo === 'forca') while (linha.nextElementSibling?.dataset.tipo === 'drop') linha.nextElementSibling.remove();
            linha.remove();
            return;
        }
        if (!e.target.closest('[data-salvar]')) return;
        const quando = lerDataRegistro(fundo.querySelector('#et-dia').value, fundo.querySelector('#et-hora').value);
        if (!quando) return showToast('Escolha um dia de até 1 ano atrás, sem ser no futuro.', 'error');
        const num = (el, sel) => parseFloat(String(el.querySelector(sel)?.value || '').replace(',', '.')) || 0;
        const detalhes = [...fundo.querySelectorAll('.et-ex')].map(bx => {
            const nome = bx.querySelector('.et-nome').textContent, tipo = bx.dataset.tipo;
            if (tipo === 'cardio') { const l = bx.querySelector('.et-serie'); return { exercicio: nome, tipo, duracao_min: num(l, '.et-min'), distancia_km: num(l, '.et-km'), fc_media: num(l, '.et-fc') }; }
            const series = [...bx.querySelectorAll('.et-serie')].map(l => tipo === 'tempo'
                ? { segundos: num(l, '.et-seg'), carga: num(l, '.et-carga') }
                : { carga: num(l, '.et-carga'), reps: num(l, '.et-reps'), ...(l.dataset.tipo === 'drop' ? { drop: 1 } : {}) });
            return { exercicio: nome, tipo, series };
        }).filter(x => x.tipo === 'cardio' || x.series.length);
        const botao = e.target.closest('[data-salvar]');
        botao.disabled = true;
        try {
            const r = await fetch('/api/public/treino/editar', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ token: ALUNO_TOKEN, id: t.id, data_realizada: quando, duracao_minutos: parseInt(fundo.querySelector('#et-duracao').value) || 0, detalhes }) });
            const d = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(d.erro || '');
            fechar();
            showToast('Treino corrigido.', 'success');
            await atualizarHistoricoTreinos();
        } catch (err) {
            botao.disabled = false;
            showToast(err.message || 'Não foi possível salvar. Tente de novo.', 'error');
        }
    });
    document.addEventListener('keydown', tecla);
    document.body.appendChild(fundo);
    fundo.querySelector('#et-dia').focus();
}
// Depois de corrigir ou registrar: recarrega histórico, últimas cargas e a aba Evolução sem mexer no resto
async function atualizarHistoricoTreinos() {
    try {
        const r = await fetch(`/api/public/aluno_data/${ALUNO_TOKEN}`);
        if (!r.ok) return;
        const d = await r.json();
        dadosGlobais.historico_treinos = d.historico_treinos || [];
        dadosGlobais.ultimas_cargas = d.ultimas_cargas || {};
        renderizarEvolucao();
    } catch { /* sem rede: a lista atualiza na próxima abertura */ }
}

// ---------- Exercício por tempo (prancha, isometria): segundos no lugar de repetições, com cronômetro na série ----------
function cardTempo(ex, exIdx) {
    const s = Math.min(parseInt((ex.series || "1").toString().match(/\d+/) || 1), 20);
    const ultima = (dadosGlobais.ultimas_cargas || {})[(ex.nome || "Exercício").trim()];
    const ult = ultima && ultima.tipo === 'tempo' ? ultima : null;
    const alvo = parseInt(String(ex.reps || '').match(/\d+/g)?.pop()) || '';
    let tags = `<span class="exercise-tag reps"><i class="fa-solid fa-stopwatch"></i> ${esc(ex.reps || '-')}</span>`;
    if (ex.rest && ex.rest !== '0') tags += `<span class="exercise-tag rest">⏳ ${esc(ex.rest)}</span>`;
    if (ex.tecnica || ex.tech) tags += `<span class="exercise-tag special">${esc(ex.tecnica || ex.tech)}</span>`;
    let rows = '';
    for (let i = 1; i <= s; i++) {
        rows += `<div class="set-row tempo-row">
                    <span class="set-num">${i}</span>
                    <input type="number" placeholder="${ult ? ult.segundos : (alvo || 'seg')}" class="set-input tempo-input" inputmode="numeric" aria-label="Segundos">
                    <button type="button" class="btn-cronometro-serie" onclick="cronometrarSerie(this)" aria-label="Cronometrar"><i class="fa-solid fa-play"></i></button>
                    <input type="number" placeholder="${ult && ult.carga ? esc(String(ult.carga)) : 'kg'}" class="set-input carga-input" inputmode="decimal" aria-label="Carga extra">
                    <button class="btn btn-check-set" onclick="toggleSet(this, ${jarg(String(ex.rest || '0'))})"><i class="fa-solid fa-check"></i></button>
                 </div>`;
    }
    return `<div class="exercise-card" data-tipo="tempo" data-alvo="${alvo}">
                <div class="flex-between" style="margin-bottom:12px;">
                    <div style="flex:1; min-width:0;"><div style="display:flex; align-items:center; gap:6px; margin-bottom:4px;"><span class="exercise-number">${exIdx + 1}</span><h4 class="m-0 ex-nome" style="font-size:0.98rem; font-weight:800; color:var(--dark); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${esc(ex.nome || "Exercício")}</h4></div><div>${tags}</div></div>
                    <button class="btn-swap" style="width:38px; height:38px; background:#f7fee7; border-color:#d9f99d; margin-left:10px;" onclick="verExecucao(${jarg(ex.nome || 'Exercício')}, ${jarg(ex.video || '')})" title="Ver execução"><i class="fa-solid fa-play text-primary" style="font-size:0.75rem;"></i></button>
                </div>
                <div class="tempo-cab"><span class="set-num"></span><span>Segundos</span><span style="width:40px"></span><span>Carga extra</span><span style="width:40px"></span></div>
                ${ult ? `<p class="ultima-carga"><i class="fa-solid fa-clock-rotate-left"></i> Última vez: <b>${ult.segundos} s${ult.carga ? ` · ${esc(String(ult.carga))} kg` : ''}</b>${ult.recorde_segundos ? ` <span>Recorde ${ult.recorde_segundos} s</span>` : ''}</p>` : ''}
                ${rows}
            </div>`;
}
// Toca para contar, toca de novo para parar: o tempo vai para o campo. Com meta, apita ao chegar nela.
let cronoSerie = null;
function cronometrarSerie(btn) {
    const row = btn.closest('.set-row'), input = row.querySelector('.tempo-input');
    if (cronoSerie && cronoSerie.btn === btn) {
        clearInterval(cronoSerie.id); cronoSerie = null;
        btn.classList.remove('rodando'); btn.innerHTML = '<i class="fa-solid fa-play"></i>';
        const ok = row.querySelector('.btn-check-set');
        if (input.value > 0 && !ok.classList.contains('completed')) ok.click();
        return;
    }
    if (cronoSerie) cronometrarSerie(cronoSerie.btn);
    const alvo = parseInt(row.closest('.exercise-card').dataset.alvo) || 0, inicio = Date.now();
    input.value = 0;
    btn.classList.add('rodando'); btn.innerHTML = '<i class="fa-solid fa-stop"></i>';
    cronoSerie = { btn, id: setInterval(() => {
        const s = Math.floor((Date.now() - inicio) / 1000);
        if (String(s) !== input.value) {
            input.value = s;
            if (alvo && s === alvo && navigator.vibrate) navigator.vibrate([200, 80, 200]);
        }
    }, 250) };
}

// ---------- Drop-set e bi-set: o app conduz a sequência ----------
// Linha de queda logo abaixo da série; a carga sugerida cai ~20% a cada queda
function linhaDrop(d, rest) {
    return `<div class="set-row drop-row" data-drop="${d}">
                <span class="set-num" aria-hidden="true"><i class="fa-solid fa-turn-down"></i></span>
                <input type="number" placeholder="kg" class="set-input carga-input" inputmode="decimal" aria-label="Carga do drop">
                <input type="number" placeholder="reps" class="set-input reps-input" inputmode="numeric" aria-label="Repetições do drop">
                <button class="btn btn-check-set" onclick="toggleSet(this, ${jarg(String(rest || '0'))})"><i class="fa-solid fa-check"></i></button>
            </div>`;
}
function dropsDa(row) {
    const lista = [];
    for (let r = row.nextElementSibling; r && r.classList.contains('drop-row'); r = r.nextElementSibling) lista.push(r);
    return lista;
}
function serieDoDrop(row) {
    let r = row;
    while (r && r.classList.contains('drop-row')) r = r.previousElementSibling;
    return r;
}
function cargaPasso(kg) { const passo = kg < 20 ? 1 : 2.5; return Math.max(passo, Math.round(kg / passo) * passo); }
function sugerirDrops(row) {
    const principal = row.classList.contains('drop-row') ? serieDoDrop(row) : row;
    if (!principal) return;
    const ler = inp => parseFloat(String(inp.value || inp.placeholder).replace(',', '.'));
    let anterior = ler(principal.querySelector('.carga-input'));
    dropsDa(principal).forEach(d => {
        const inp = d.querySelector('.carga-input');
        inp.placeholder = anterior > 0 ? String(cargaPasso(anterior * 0.8)) : 'kg';
        anterior = ler(inp);
    });
}
document.addEventListener('input', e => { if (e.target.classList?.contains('carga-input') && e.target.closest('.set-row')) sugerirDrops(e.target.closest('.set-row')); });
function destacarProxima(row) {
    document.querySelectorAll('.set-row.proxima').forEach(r => r.classList.remove('proxima'));
    row.classList.add('proxima');
    row.scrollIntoView({ block: 'center', behavior: 'smooth' });
    setTimeout(() => row.classList.remove('proxima'), 2500);
}
// Depois de marcar a série: vai para o drop, ou para o próximo exercício do bi-set. Devolve true quando ainda não é hora de descansar.
function seguirSequencia(row) {
    const drop = dropsDa(row)[0];
    if (drop && !drop.querySelector('.btn-check-set.completed')) { destacarProxima(drop); return true; }
    const card = row.closest('.exercise-card'), combo = card?.closest('.combo');
    if (!combo) return false;
    const principal = row.classList.contains('drop-row') ? serieDoDrop(row) : row;
    const idx = [...card.querySelectorAll('.set-row:not(.cardio-row):not(.drop-row)')].indexOf(principal);
    const cards = [...combo.querySelectorAll('.exercise-card')], i = cards.indexOf(card);
    const alvo = cards[i + 1]?.querySelectorAll('.set-row:not(.cardio-row):not(.drop-row)')[idx];
    if (alvo && !alvo.querySelector('.btn-check-set.completed')) { destacarProxima(alvo); return true; }
    // fim da volta: descansa e já mostra a próxima série do primeiro exercício
    const volta = cards[0].querySelectorAll('.set-row:not(.cardio-row):not(.drop-row)')[idx + 1];
    if (volta) destacarProxima(volta);
    return false;
}

// ---------- Calculadora de anilhas (ideia do openGym): ao digitar a carga, mostra o que vai de cada lado da barra ----------
const ANILHAS = [25, 20, 15, 10, 5, 2.5, 1.25];
function usaBarraOlimpica(nome) {
    const n = String(nome || '').toLowerCase();
    if (/smith|halter|barra fixa|barra w|polia|na barra|rosca|eleva/.test(n)) return false;
    return /com barra|levantamento terra|agachamento (livre|frontal)|clean/.test(n);
}
function calcularAnilhas(total, barra) {
    let lado = Math.round((total - barra) / 2 * 100) / 100;
    const usadas = [];
    for (const p of ANILHAS) while (lado >= p - 1e-9) { usadas.push(p); lado = Math.round((lado - p) * 100) / 100; }
    return { usadas, sobra: lado * 2 };
}
function mostrarAnilhas(input) {
    const card = input.closest('.exercise-card[data-barra]');
    const box = card?.querySelector('.anilhas');
    if (!box) return;
    const barra = parseFloat(card.dataset.barra) || 20;
    const total = parseFloat(String(input.value || input.placeholder).replace(',', '.'));
    const tt = x => (window.t ? window.t(x) : x);
    const kg = n => Number(n).toLocaleString(document.documentElement.lang || 'pt-BR', { maximumFractionDigits: 2 });
    if (!(total > 0)) { box.hidden = true; return; }
    box.hidden = false;
    if (total < barra) { box.innerHTML = `<i class="fa-solid fa-dumbbell"></i> <span>${esc(tt('Menos que a barra ({0} kg)').replace('{0}', kg(barra)))}</span>`; return; }
    const { usadas, sobra } = calcularAnilhas(total, barra);
    const chips = usadas.map(p => `<b class="anilha a${String(p).replace('.', '_')}">${kg(p)}</b>`).join('');
    box.innerHTML = `<i class="fa-solid fa-dumbbell"></i> <span>${usadas.length ? esc(tt('De cada lado:')) : esc(tt('Só a barra'))}</span>${chips}`
        + (sobra > 0.001 ? `<small>${esc(tt('faltam {0} kg para fechar').replace('{0}', kg(sobra)))}</small>` : '')
        + `<small>${esc(tt('barra de {0} kg').replace('{0}', kg(barra)))}</small>`;
}
document.addEventListener('input', e => { if (e.target.classList?.contains('carga-input')) mostrarAnilhas(e.target); });
document.addEventListener('focusin', e => { if (e.target.classList?.contains('carga-input')) mostrarAnilhas(e.target); });

// ---------- Arrastar a série (ideia do openGym): para a esquerda apaga (com Desfazer), para a direita duplica ----------
function renumerarSeries(card) {
    card.querySelectorAll('.set-row:not(.cardio-row):not(.drop-row)').forEach((r, i) => { const n = r.querySelector('.set-num'); if (n) n.textContent = i + 1; });
}
function marcarCardFeito(card) {
    const falta = card.querySelectorAll('.btn-check-set:not(.completed)').length;
    card.classList.toggle('feito', falta === 0 && card.querySelectorAll('.btn-check-set').length > 0);
}
function avisoDesfazer(texto, desfazer) {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = 'toast info toast-desfazer';
    toast.innerHTML = `<i class="fa-solid fa-trash-can text-primary"></i> <span>${esc(texto)}</span><button type="button">${esc(window.t ? t('Desfazer') : 'Desfazer')}</button>`;
    container.appendChild(toast);
    const sair = () => { toast.classList.add('leaving'); toast.addEventListener('animationend', () => toast.remove(), { once: true }); };
    const tempo = setTimeout(sair, 5000);
    toast.querySelector('button').onclick = () => { clearTimeout(tempo); desfazer(); sair(); };
}
function apagarSerie(row) {
    const card = row.closest('.exercise-card');
    if (card.querySelectorAll('.set-row:not(.cardio-row):not(.drop-row)').length <= 1) { showToast('O exercício precisa de pelo menos uma série.', 'warning'); return; }
    const bloco = [row, ...dropsDa(row)];
    const pai = row.parentElement, depois = bloco[bloco.length - 1].nextSibling;
    bloco.forEach(r => r.remove());
    renumerarSeries(card); marcarCardFeito(card); updateTreinoProgress();
    avisoDesfazer('Série apagada.', () => { bloco.forEach(r => pai.insertBefore(r, depois)); renumerarSeries(card); marcarCardFeito(card); updateTreinoProgress(); });
}
function duplicarSerie(row) {
    const card = row.closest('.exercise-card');
    if (card.querySelectorAll('.set-row:not(.cardio-row):not(.drop-row)').length >= 20) { showToast('Máximo de 20 séries por exercício.', 'warning'); return; }
    const bloco = [row, ...dropsDa(row)];
    const novas = bloco.map(r => {
        const nova = r.cloneNode(true);
        nova.removeAttribute('id');
        nova.classList.remove('completed', 'recorde', 'sw-esq', 'sw-dir', 'proxima');
        nova.style.transform = ''; nova.style.background = '';
        nova.querySelector('.btn-check-set')?.classList.remove('completed');
        // o clone não leva o que foi digitado: copia carga e repetições
        const de = r.querySelectorAll('.set-input'), para = nova.querySelectorAll('.set-input');
        de.forEach((inp, i) => { if (para[i]) para[i].value = inp.value; });
        return nova;
    });
    bloco[bloco.length - 1].after(...novas);
    renumerarSeries(card); card.classList.remove('feito'); updateTreinoProgress();
    if (navigator.vibrate) navigator.vibrate(10);
}
function ligarArrasteSeries() {
    const box = document.getElementById('treino-content');
    if (!box || box.dataset.arraste) return;
    box.dataset.arraste = '1';
    let g = null;
    const LIMITE = 80;
    box.addEventListener('pointerdown', e => {
        const row = e.target.closest('.set-row:not(.cardio-row):not(.drop-row)');
        if (!row || e.button > 0) return;
        g = { row, x: e.clientX, y: e.clientY, dx: 0, ativo: false, id: e.pointerId };
    });
    box.addEventListener('pointermove', e => {
        if (!g || e.pointerId !== g.id) return;
        const dx = e.clientX - g.x, dy = e.clientY - g.y;
        if (!g.ativo) {
            if (Math.abs(dy) > 10 && Math.abs(dy) > Math.abs(dx)) { g = null; return; } // é rolagem
            if (Math.abs(dx) < 12) return;
            g.ativo = true;
            try { g.row.setPointerCapture(e.pointerId); } catch { /* ponteiro já solto */ }
            g.row.classList.add('arrastando');
            document.activeElement?.blur?.();
        }
        g.dx = Math.max(-140, Math.min(140, dx));
        g.row.style.transform = `translateX(${g.dx}px)`;
        g.row.classList.toggle('sw-esq', g.dx < -LIMITE / 2);
        g.row.classList.toggle('sw-dir', g.dx > LIMITE / 2);
    });
    const soltar = () => {
        if (!g) return;
        const { row, dx, ativo } = g;
        g = null;
        if (!ativo) return;
        box.dataset.acabouDeArrastar = '1';
        setTimeout(() => delete box.dataset.acabouDeArrastar, 60);
        row.classList.remove('arrastando', 'sw-esq', 'sw-dir');
        row.style.transform = '';
        if (dx <= -LIMITE) apagarSerie(row);
        else if (dx >= LIMITE) duplicarSerie(row);
    };
    box.addEventListener('pointerup', soltar);
    box.addEventListener('pointercancel', soltar);
    // um clique que veio de um arraste não marca a série nem foca o campo
    box.addEventListener('click', e => { if (box.dataset.acabouDeArrastar) { e.stopPropagation(); e.preventDefault(); } }, true);
    try {
        if (!localStorage.getItem('pumpo_dica_arraste')) {
            const primeiro = box.querySelector('.exercise-card:not(.cardio-card) .set-row');
            if (primeiro) {
                const dica = document.createElement('p');
                dica.className = 'dica-arraste';
                dica.innerHTML = '<i class="fa-solid fa-hand-pointer"></i> <span>Arraste a série para a esquerda para apagar, para a direita para duplicar.</span>';
                primeiro.before(dica);
                localStorage.setItem('pumpo_dica_arraste', '1');
            }
        }
    } catch { /* sem localStorage: segue sem a dica */ }
}

function toggleSet(btn, rest) {
    const isCompleted = btn.classList.contains('completed');
    if (!isCompleted) btn.parentElement.querySelectorAll('.set-input').forEach(inp => {
        if (inp.value === '' && /^\d+([.,]\d+)?$/.test(inp.placeholder)) inp.value = inp.placeholder.replace(',', '.');
    });
    btn.classList.toggle('completed'); btn.parentElement.classList.toggle('completed');
    if (!isCompleted) {
        if (navigator.vibrate) navigator.vibrate(12);
        conferirRecorde(btn.parentElement);
        const card = btn.closest('.exercise-card');
        if (card && card.querySelectorAll('.btn-check-set:not(.completed)').length === 0 && !card.classList.contains('feito')) {
            card.classList.add('feito');
        }
    } else {
        btn.closest('.exercise-card')?.classList.remove('feito');
    }
    updateTreinoProgress();
    if (!isCompleted && !seguirSequencia(btn.parentElement) && !modoRegistro) iniciarCronometro(rest);
}

// Carga acima do melhor que o aluno já fez nesse exercício: avisa na hora (uma vez por exercício)
function conferirRecorde(row) {
    const card = row.closest('.exercise-card');
    const input = row.querySelector('.carga-input');
    if (!card || !input || row.classList.contains('drop-row')) return;
    const carga = parseFloat(String(input.value).replace(',', '.')) || 0;
    const recorde = parseFloat(card.dataset.recorde) || 0;
    if (!recorde || carga <= recorde || card.dataset.avisado) return;
    card.dataset.avisado = '1';
    row.classList.add('recorde');
    const nome = card.querySelector('.ex-nome')?.textContent || 'exercício';
    showToast(`Novo recorde em ${nome}: ${carga} kg!`, 'success');
}

// Confete curto na tela de treino concluído
function soltarConfete() {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const cores = ['#a3e635', '#22c55e', '#38bdf8', '#fbbf24', '#f472b6'];
    const box = document.createElement('div');
    box.className = 'confete';
    for (let i = 0; i < 70; i++) {
        const c = document.createElement('i');
        c.style.cssText = `left:${Math.random() * 100}%; background:${cores[i % cores.length]};` +
            `--dx:${(Math.random() - .5) * 160}px; --rot:${(Math.random() - .5) * 900}deg;` +
            `animation-delay:${Math.random() * .25}s; animation-duration:${1.4 + Math.random() * 1}s;` +
            `width:${6 + Math.random() * 5}px; height:${8 + Math.random() * 8}px;`;
        box.appendChild(c);
    }
    document.body.appendChild(box);
    setTimeout(() => box.remove(), 2800);
}
function updateTreinoProgress() {
    const total = document.querySelectorAll('.btn-check-set').length, done = document.querySelectorAll('.btn-check-set.completed').length;
    const p = total === 0 ? 0 : Math.round((done / total) * 100);
    document.getElementById('treino-perc-bar').style.width = p + '%'; document.getElementById('treino-perc-text').innerText = p + '%';
}

function iniciarCronometro(restText) {
    const segs = parseInt((restText || '').replace(/[^0-9]/g, '')) || 0;
    if (segs <= 0) return;
    clearInterval(timerInterval); tempoRestante = segs;
    const ft = document.getElementById('floating-timer'); ft.classList.remove('finished');
    document.getElementById('timer-display').innerText = formatarTempo(tempoRestante); ft.style.display = 'flex';
    timerInterval = setInterval(() => {
        tempoRestante--; document.getElementById('timer-display').innerText = formatarTempo(tempoRestante);
        if (tempoRestante <= 0) {
            clearInterval(timerInterval); ft.classList.add('finished');
            if (navigator.vibrate) navigator.vibrate([300, 100, 300]);
            try {
                const ctx = new (window.AudioContext || window.webkitAudioContext)();
                [0, 0.15, 0.3].forEach(delay => {
                    const osc = ctx.createOscillator(), gain = ctx.createGain();
                    osc.connect(gain); gain.connect(ctx.destination); osc.frequency.value = 880;
                    gain.gain.setValueAtTime(0.3, ctx.currentTime + delay); gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + delay + 0.2);
                    osc.start(ctx.currentTime + delay); osc.stop(ctx.currentTime + delay + 0.2);
                });
            } catch(e) {}
            setTimeout(fecharCronometro, 4500);
        }
    }, 1000);
}
function fecharCronometro() { clearInterval(timerInterval); document.getElementById('floating-timer').style.display = 'none'; }
function formatarTempo(s) { return `${Math.floor(s / 60).toString().padStart(2, '0')}:${(s % 60).toString().padStart(2, '0')}`; }

async function finalizarTreino() {
    const doneBtns = document.querySelectorAll('.btn-check-set.completed');
    const total = document.querySelectorAll('.btn-check-set').length;
    if (doneBtns.length === 0) return showToast("Conclua ao menos uma série antes de finalizar.", "error");

    let quando = null, mins = Math.ceil(tempoGlobalSegundos / 60);
    if (modoRegistro) {
        quando = lerDataRegistro();
        if (!quando) return showToast('Escolha um dia de até 1 ano atrás, sem ser no futuro.', 'error');
        mins = Math.min(600, Math.max(0, parseInt(document.getElementById('registro-duracao').value) || 0));
    }
    clearInterval(globalTimerInterval);
    const val = document.getElementById('workout-cards-container').dataset.selected;
    const tr = dadosGlobais.treino.ficha[val].titulo;
    const st = doneBtns.length === total ? `Completo (${mins}m)` : `Parcial (${doneBtns.length}/${total}) em ${mins}m`;

    let volumeTotalKg = 0;
    let detalhesExercicio = [];

    document.querySelectorAll('.exercise-card').forEach(card => {
        const exNome = card.querySelector('.ex-nome').innerText;
        if (card.dataset.tipo === 'cardio') {
            if (!card.querySelector('.set-row.completed')) return;
            const v = sel => parseFloat(String(card.querySelector(sel).value).replace(',', '.')) || 0;
            detalhesExercicio.push({ exercicio: exNome, tipo: 'cardio', duracao_min: v('.cardio-min'), distancia_km: v('.cardio-km'), fc_media: v('.cardio-fc') });
            return;
        }
        if (card.dataset.tipo === 'tempo') {
            const series = [...card.querySelectorAll('.set-row.completed')].map(row => ({
                segundos: parseInt(row.querySelector('.tempo-input').value) || 0,
                carga: parseFloat(String(row.querySelector('.carga-input').value).replace(',', '.')) || 0,
            })).filter(x => x.segundos > 0);
            if (series.length) detalhesExercicio.push({ exercicio: exNome, tipo: 'tempo', series });
            return;
        }
        let seriesConcluidas = [];

        card.querySelectorAll('.set-row.completed').forEach(row => {
            const carga = parseFloat(String(row.querySelector('.carga-input').value).replace(',', '.')) || 0;
            const reps = parseInt(row.querySelector('.reps-input').value) || 0;
            volumeTotalKg += (carga * reps);
            seriesConcluidas.push(row.classList.contains('drop-row') ? { carga, reps, drop: parseInt(row.dataset.drop) || 1 } : { carga, reps });
        });

        if (seriesConcluidas.length > 0) {
            detalhesExercicio.push({ exercicio: exNome, series: seriesConcluidas });
        }
    });

    const payloadTreino = {
        token: ALUNO_TOKEN,
        treino_nome: tr,
        status: st,
        duracao_minutos: mins,
        volume_total_kg: volumeTotalKg,
        detalhes: detalhesExercicio
    };
    if (quando) payloadTreino.data_realizada = quando;

    document.getElementById('cel-treino-nome').innerText = tr;
    document.getElementById('cel-series').innerText = `${doneBtns.length}/${total}`;
    document.getElementById('cel-tempo').innerText = mins + 'm';
    document.getElementById('cel-status').innerText = doneBtns.length === total ? '🎯 Completo' : '⚡ Parcial';

    try {
        const resp = await fetch('/api/public/treino/concluir', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payloadTreino)
        });
        const salvo = await resp.json().catch(() => ({}));
        if (!resp.ok) throw new Error(salvo.erro || '');
        treinoConcluidoId = salvo.id || null;
        modoRegistro = false;
        montarEscalaPSE();
        const boxRec = document.getElementById('cel-recordes');
        const recs = salvo.recordes || [];
        boxRec.hidden = !recs.length;
        boxRec.innerHTML = recs.length ? `<strong><i class="fa-solid fa-medal"></i> ${recs.length === 1 ? 'Novo recorde!' : recs.length + ' novos recordes!'}</strong>` +
            recs.map(r => `<div>${esc(r.exercicio)}: <s>${esc(String(r.antes))} kg</s> → <b>${esc(String(r.agora))} kg</b></div>`).join('') : '';
        document.getElementById('celebration-overlay').classList.remove('hidden');
        soltarConfete();
        document.getElementById('workout-cards-container').dataset.selected = "";
        prepararAbaTreino();
        document.getElementById('treino-content').innerHTML = '';
        document.getElementById('btn-finalizar-treino-box').style.display = 'none';
        document.getElementById('box-progresso-treino').style.display = 'none';
        carregarDados();
    try { const aba = sessionStorage.getItem('aba-aluno'); if (aba) switchTab(aba); } catch (e) {}
    } catch(e) {
        // o treino continua na tela: volta o cronômetro para o aluno tentar de novo
        if (!modoRegistro) ligarCronometroGeral();
        showToast(e.message || "Erro ao salvar treino.", "error");
    }
}
function fecharCelebracao() { document.getElementById('celebration-overlay').classList.add('hidden'); }

// ---------- Esforço (PSE) e dor ----------
let treinoConcluidoId = null, pseEscolhido = null;
function montarEscalaPSE() {
    pseEscolhido = null;
    document.getElementById('cel-dor').checked = false;
    document.getElementById('cel-dor-local').hidden = true;
    document.getElementById('cel-dor-local').value = '';
    document.getElementById('cel-obs').value = '';
    document.getElementById('pse-escala').innerHTML = Array.from({ length: 10 }, (_, i) =>
        `<button type="button" role="radio" aria-checked="false" class="pse-btn" style="--n:${i}" onclick="escolherPSE(${i + 1}, this)">${i + 1}</button>`).join('');
}
function escolherPSE(n, btn) {
    pseEscolhido = n;
    document.querySelectorAll('.pse-btn').forEach(b => { const on = b === btn; b.classList.toggle('on', on); b.setAttribute('aria-checked', on); });
}
async function enviarFeedbackTreino() {
    const dor = document.getElementById('cel-dor').checked;
    const obs = document.getElementById('cel-obs').value.trim();
    if (treinoConcluidoId && (pseEscolhido || dor || obs)) {
        try {
            await fetch('/api/public/treino/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ token: ALUNO_TOKEN, id: treinoConcluidoId, pse: pseEscolhido, dor, dor_local: document.getElementById('cel-dor-local').value, obs }) });
            if (dor) showToast('Seu treinador vai ver o que você sentiu. Se a dor for forte, pare e procure ajuda.', 'success');
        } catch (e) { /* o treino já foi salvo; o recado é opcional */ }
    }
    fecharCelebracao();
}

// Vídeo próprio do treinador (YouTube vira player; outros links abrem no app de origem). Sem vídeo, busca um GIF.
function idYoutube(url) {
    const m = String(url || '').match(/(?:youtube\.com\/(?:watch\?v=|shorts\/|embed\/)|youtu\.be\/)([\w-]{11})/);
    return m ? m[1] : null;
}
async function finalizarDescanso() {
    try {
        await fetch('/api/public/treino/concluir', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token: ALUNO_TOKEN, treino_nome: "Descanso", status: "Descansou", duracao_minutos: 0, volume_total_kg: 0, detalhes: [] })
        });
        showToast("Descanso registrado! Recuperação é fundamental. 💤", "success");
        prepararAbaTreino(); document.getElementById('btn-descanso-box').style.display = 'none';
        carregarDados();
    } catch(e) { showToast("Erro ao registrar descanso.", "error"); }
}

// ==========================================
// MÓDULO: EVOLUÇÃO (MÉTRICAS DE FORÇA + MEDIDAS)
// ==========================================
function mostrarMaisTreinos(btn) {
    btn.parentElement.querySelectorAll('.atividade-linha[hidden]').forEach(l => { l.hidden = false; });
    btn.remove();
}
function renderizarEvolucao() {
    const divEvo = document.getElementById('evolucao-content');
    const evos = dadosGlobais.evolucao || [];
    const historicoTreinos = dadosGlobais.historico_treinos || [];

    let htmlFinal = '';

    if (historicoTreinos.length > 0) {
        const treinosForca = historicoTreinos.filter(t => t.volume_total_kg > 0);
        let listaTreinosHtml = '';
        const ultimosTreinos = [...historicoTreinos].reverse().slice(0, 30);

        ultimosTreinos.forEach((t, i) => {
            const isDescanso = t.treino_nome === 'Descanso';
            const dataF = t.data ? t.data.substring(0, 10).split('-').reverse().join('/') : 'Recente';
            const icon = isDescanso ? '💤' : '🎯';
            const infoRight = isDescanso ? '<span style="color:#94a3b8; font-size:0.8rem; font-weight:700;">Descanso</span>' :
                `<span style="display:block; color:var(--primary); font-weight:800; font-size:0.95rem; line-height:1;">${t.volume_total_kg} <small style="font-size:0.6rem;">KG</small></span>
                 <span style="font-size:0.6rem; color:#94a3b8; text-transform:uppercase; font-weight:700;">Volume</span>`;

            const corrigir = !isDescanso && t.id ? `<button type="button" class="btn-corrigir-treino" onclick="editarTreinoSalvo(${Number(t.id)})" title="Corrigir treino" aria-label="Corrigir treino"><i class="fa-solid fa-pen"></i></button>` : '';
            listaTreinosHtml += `
            <div class="atividade-linha"${i >= 4 ? ' hidden' : ''}>
                <div style="flex:1; min-width:0;">
                    <strong style="color:var(--dark); font-size:0.9rem; display:block; margin-bottom:2px;">${icon} ${esc(t.treino_nome || t.treino || 'Treino')}</strong>
                    <span style="color:#94a3b8; font-size:0.75rem;"><i class="fa-regular fa-clock" style="margin-right:4px;"></i>${t.duracao_minutos || '--'} min &nbsp;•&nbsp; ${dataF}${t.editado ? ' &nbsp;•&nbsp; <span>Corrigido</span>' : ''}</span>
                </div>
                <div style="text-align:right;">${infoRight}</div>
                ${corrigir}
            </div>`;
        });

        const botaoVerMais = '<button type="button" class="btn-ver-mais" onclick="mostrarMaisTreinos(this)">Ver mais treinos</button>';
        const totalCarga = historicoTreinos.reduce((acc, curr) => acc + (curr.volume_total_kg || 0), 0);

        htmlFinal += `
        <div class="card-padrao">
            <div class="card-header tom-verde">
                <span><i class="fa-solid fa-fire text-primary" style="margin-right:6px;"></i>Desempenho de Treino</span>
            </div>
            <div class="evo-grid">
                <div class="evo-box" style="text-align:center;">
                    <span style="margin-bottom:8px;">Treinos Concluídos</span>
                    <strong class="text-primary" style="font-size:2rem;">${historicoTreinos.length}</strong>
                </div>
                <div class="evo-box" style="text-align:center;">
                    <span style="margin-bottom:8px;">Carga Total Movida</span>
                    <strong style="color:var(--dark); font-size:1.5rem;">${totalCarga.toLocaleString('pt-BR')} <small style="font-size:0.8rem; color:#64748b;">kg</small></strong>
                </div>
            </div>
            <div style="padding:0 16px 16px;">
                <h4 style="font-size:0.75rem; color:#94a3b8; margin:10px 0 5px 0; text-transform:uppercase; letter-spacing:0.5px;">Últimas Atividades</h4>
                ${listaTreinosHtml}
                ${ultimosTreinos.length > 4 ? botaoVerMais : ''}
            </div>
        </div>`;

        htmlFinal += '<div id="evo-analise"></div>';

        if (treinosForca.length > 1) {
            htmlFinal += `
            <div class="card-padrao">
                <div class="card-header"><span><i class="fa-solid fa-chart-line text-primary" style="margin-right:6px;"></i>Evolução de Carga (Volume)</span></div>
                <div style="padding:16px;"><canvas id="chartVolume" style="max-height:180px;"></canvas></div>
            </div>`;
        }
    } else {
        htmlFinal += `<div class="card-padrao"><div style="padding:30px 20px; text-align:center; color:#94a3b8;"><i class="fa-solid fa-dumbbell fa-2x" style="margin-bottom:10px; opacity:0.5;"></i><p style="margin:0; font-size:0.9rem;">Nenhum treino registrado ainda. Comece hoje!</p></div></div>`;
    }

    if (evos.length === 0) {
        htmlFinal += `<div class="empty-state"><i class="fa-solid fa-scale-balanced"></i><p>Ainda não há avaliações registradas.</p></div>`;
    } else {
        const primeira = evos[0], ultima = evos[evos.length - 1];
        const p_primeira = primeira.peso || 0, p_ultima = ultima.peso || 0;
        const diff = p_ultima - p_primeira;

        let badgeDiff = '';
        if (diff < 0) badgeDiff = `<span class="text-success" style="font-size:1.1rem; font-weight:800;"><i class="fa-solid fa-arrow-down"></i> ${Math.abs(diff).toFixed(1)}kg</span>`;
        else if (diff > 0) badgeDiff = `<span class="text-danger" style="font-size:1.1rem; font-weight:800;"><i class="fa-solid fa-arrow-up"></i> ${diff.toFixed(1)}kg</span>`;
        else badgeDiff = `<span class="text-muted" style="font-size:1.1rem; font-weight:800;"><i class="fa-solid fa-minus"></i> Manteve</span>`;

        let fotosHtml = '';
        const comFoto = evos.filter(e => e.foto_frente || e.foto_perfil || e.foto_costas);
        if (comFoto.length >= 2 && window.AntesDepois) {
            fotosHtml = `<div class="card-padrao"><div class="card-header"><span><i class="fa-solid fa-images text-primary" style="margin-right:6px;"></i>Antes e depois</span></div><div id="aluno-antes-depois" style="padding:14px 16px 16px;"></div></div>`;
        } else if (ultima.foto_frente || ultima.foto_perfil || ultima.foto_costas) {
            fotosHtml = `<div style="display:flex; gap:10px; overflow-x:auto; padding:16px; background:white; border:1px solid #e8eef4; border-radius:var(--radius-card); margin-bottom:16px; scrollbar-width:none;">`;
            ['foto_frente','foto_perfil','foto_costas'].forEach(k => { if (ultima[k]) fotosHtml += `<img src="${ultima[k]}" style="width:115px; height:155px; object-fit:cover; border-radius:12px; box-shadow:0 4px 10px rgba(0,0,0,0.1); flex-shrink:0;">`; });
            fotosHtml += `</div>`;
        }

        let tabelaHtml = '';
        for (let i = evos.length - 1; i >= 0; i--) {
            const dataF = (evos[i].data || '').split('-').reverse().join('/');
            tabelaHtml += `<tr><td>${dataF}</td><td><strong>${evos[i].peso || 0} kg</strong></td><td>${evos[i].bf || '--'}%</td></tr>`;
        }

        htmlFinal += `
        ${fotosHtml}
        <div class="card-padrao">
            <div class="card-header" style="background:#fffbeb; color:#d97706; border-color:#fef3c7;"><span><i class="fa-solid fa-star"></i> Medidas Atuais</span></div>
            <div class="evo-grid">
                <div class="evo-box"><span>Peso Atual</span><strong class="text-primary">${p_ultima} kg</strong></div>
                <div class="evo-box"><span>Gordura (BF)</span><strong>${ultima.bf || '--'}%</strong></div>
                <div class="evo-box flex-between" style="grid-column:1/-1; flex-direction:row;"><span>Variação Total</span><strong>${badgeDiff}</strong></div>
            </div>
        </div>
        <div class="card-padrao">
            <div class="card-header"><span><i class="fa-solid fa-weight-scale text-primary" style="margin-right:6px;"></i>Evolução de Peso</span></div>
            <div style="padding:16px;"><canvas id="chartEvo" style="max-height:200px;"></canvas></div>
        </div>
        <div class="card-padrao">
            <div class="card-header"><span><i class="fa-solid fa-clock-rotate-left text-muted" style="margin-right:6px;"></i>Histórico Corporal</span></div>
            <table class="history-table"><thead><tr><th>Data</th><th>Peso</th><th>BF%</th></tr></thead><tbody>${tabelaHtml}</tbody></table>
        </div>`;
    }

    divEvo.innerHTML = htmlFinal;
    const ad = document.getElementById('aluno-antes-depois');
    if (ad) AntesDepois.montar(ad, evos);
    if (historicoTreinos.length) carregarAnaliseAluno();

    setTimeout(() => {
        if (evos.length > 0 && document.getElementById('chartEvo')) {
            new Chart(document.getElementById('chartEvo').getContext('2d'), {
                type: 'line',
                data: { labels: evos.map(e => (e.data || '').split('-').reverse().join('/')), datasets: [{ label: 'Peso (kg)', data: evos.map(e => e.peso || 0), borderColor: '#4d7c0f', backgroundColor: 'rgba(101, 163, 13,0.08)', borderWidth: 2.5, fill: true, tension: 0.4, pointBackgroundColor: '#4d7c0f', pointRadius: 4 }] },
                options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { grid: { color: '#f1f5f9' } }, x: { grid: { display: false } } } }
            });
        }
        const treinosForca = historicoTreinos.filter(t => t.volume_total_kg > 0);
        if (treinosForca.length > 1 && document.getElementById('chartVolume')) {
            const dadosGrafico = treinosForca.slice(-10);
            new Chart(document.getElementById('chartVolume').getContext('2d'), {
                type: 'bar',
                data: {
                    labels: dadosGrafico.map(t => t.data ? t.data.substring(5,10).split('-').reverse().join('/') : ''),
                    datasets: [{ label: 'Volume (kg)', data: dadosGrafico.map(t => t.volume_total_kg), backgroundColor: '#10b981', borderRadius: 4 }]
                },
                options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { grid: { color: '#f1f5f9' } }, x: { grid: { display: false } } } }
            });
        }
    }, 100);
}

// Constância, força por exercício e recordes (calculados no servidor a partir das séries registradas)
async function carregarAnaliseAluno() {
    const box = document.getElementById('evo-analise');
    if (!box) return;
    let d;
    try { const r = await fetch(`/api/public/analise/${ALUNO_TOKEN}`); if (!r.ok) return; d = await r.json(); } catch { return; }
    const loc = window.I18N?.locale || 'pt-BR';
    const nf = (n, c = 1) => Number(n).toLocaleString(loc, { maximumFractionDigits: c });
    const ddmm = s => s.slice(8, 10) + '/' + s.slice(5, 7);
    const iso = x => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`;

    // 12 semanas em quadradinhos (segunda a domingo), hoje destacado
    const treinou = new Set(d.dias), hoje = new Date(), hojeIso = iso(hoje);
    const ini = new Date(hoje); ini.setDate(ini.getDate() - ((hoje.getDay() + 6) % 7) - 77);
    let grade = '';
    for (let x = new Date(ini); iso(x) <= hojeIso; x.setDate(x.getDate() + 1)) {
        const di = iso(x);
        grade += `<i class="${treinou.has(di) ? 'on' : ''} ${di === hojeIso ? 'hoje' : ''}" title="${ddmm(di)}"></i>`;
    }
    const semanaAtual = d.semanas[d.semanas.length - 1] || 0;
    let html = `<div class="card-padrao">
        <div class="card-header tom-verde"><span><i class="fa-solid fa-calendar-check" style="margin-right:6px;"></i>Constância</span></div>
        <div class="ev-const">
            <div class="ev-seq"><strong>${d.semanas_seguidas}</strong><span>${d.semanas_seguidas === 1 ? 'semana seguida treinando' : 'semanas seguidas treinando'}</span></div>
            <div class="ev-seq"><strong>${semanaAtual}</strong><span>${semanaAtual === 1 ? 'treino nesta semana' : 'treinos nesta semana'}</span></div>
        </div>
        <div class="ev-grade" aria-label="Dias com treino nas últimas 12 semanas">${grade}</div>
        <p class="ev-legenda">Últimas 12 semanas. Cada quadradinho é um dia; verde é dia com treino.</p>
    </div>`;

    const temMapa = window.MapaMuscular && (d.mapa || []).some(g => g.dias != null);
    if (temMapa) {
        html += `<div class="card-padrao">
            <div class="card-header"><span><i class="fa-solid fa-child-reaching text-primary" style="margin-right:6px;"></i>Mapa muscular</span></div>
            <div id="aluno-mapa" style="padding:14px 16px 16px;"></div>
        </div>`;
    }

    if (d.recordes.length) {
        html += `<div class="card-padrao">
            <div class="card-header tom-ouro"><span><i class="fa-solid fa-trophy" style="margin-right:6px;"></i>Recordes do mês</span></div>
            <div class="ev-lista">${d.recordes.map(r => `<div class="ev-item"><i class="fa-solid fa-medal ev-medalha"></i>
                <div><strong>${esc(r.exercicio)}</strong><small>${ddmm(r.data)} · força estimada de ${nf(r.anterior)} para ${nf(r.rm_est)} kg</small></div>
                <b class="ev-up">+${nf((r.rm_est / r.anterior - 1) * 100)}%</b></div>`).join('')}</div>
        </div>`;
    }

    if (d.exercicios.length) {
        const spark = s => {
            if (s.length < 2) return '';
            const min = Math.min(...s), max = Math.max(...s), amp = max - min || 1;
            const pts = s.map((v, i) => `${(i / (s.length - 1) * 100).toFixed(1)},${(26 - (v - min) / amp * 22).toFixed(1)}`).join(' ');
            return `<svg class="ev-spark" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts}" /></svg>`;
        };
        html += `<div class="card-padrao">
            <div class="card-header"><span><i class="fa-solid fa-dumbbell text-primary" style="margin-right:6px;"></i>Sua força</span></div>
            <p class="ev-legenda" style="padding:12px 16px 0; margin:0">Força máxima estimada (1 repetição) pelas cargas que você registra.</p>
            <div class="ev-lista">${d.exercicios.map(e => {
                const t = e.tendencia_pct;
                return `<div class="ev-item">
                    <div style="min-width:0; flex:1"><strong>${esc(e.exercicio)}</strong><small>Carga atual ${nf(e.carga_atual)} kg · recorde ${nf(e.rm_recorde)} kg</small></div>
                    ${spark(e.serie)}
                    <div class="ev-rm"><b>${nf(e.rm_atual)} kg</b>${t ? `<small class="${t > 0 ? 'ev-up' : 'ev-down'}">${t > 0 ? '▲' : '▼'} ${nf(Math.abs(t))}%</small>` : ''}</div>
                </div>`;
            }).join('')}</div>
        </div>`;
    }
    box.innerHTML = html;
    if (temMapa) MapaMuscular.montar(document.getElementById('aluno-mapa'), d.mapa, { faixa: d.faixa_series });
}

// Confirmação no visual do app (no lugar do confirm() do navegador)
function confirmarAluno(texto, ok = 'Confirmar', perigo = false) {
    return new Promise(resolve => {
        const fundo = document.createElement('div');
        fundo.className = 'modal-overlay';
        fundo.style.display = 'flex';
        fundo.innerHTML = `<div class="modal-box" role="dialog" aria-modal="true" style="max-width:360px; text-align:center">
            <h3 style="padding:0; margin-bottom:18px"></h3>
            <div style="display:flex; gap:10px"><button class="btn btn-outline" style="flex:1" data-v="0">Cancelar</button>
            <button class="btn ${perigo ? 'btn-danger' : 'btn-primary'}" style="flex:1" data-v="1"></button></div></div>`;
        fundo.querySelector('h3').textContent = texto;
        fundo.querySelector('[data-v="1"]').textContent = ok;
        const fechar = v => { fundo.remove(); document.removeEventListener('keydown', tecla); resolve(v); };
        const tecla = e => { if (e.key === 'Escape') fechar(false); };
        fundo.addEventListener('click', e => { const b = e.target.closest('[data-v]'); if (b) fechar(b.dataset.v === '1'); else if (e.target === fundo) fechar(false); });
        document.addEventListener('keydown', tecla);
        document.body.appendChild(fundo);
        fundo.querySelector('[data-v="1"]').focus();
    });
}

// ==========================================
// HIDRATAÇÃO E DEMAIS FUNÇÕES
// ==========================================
function addWater(amount) {
    const key = new Date().toISOString().split('T')[0];
    let cur = parseInt(localStorage.getItem('pumpo_water_' + key)) || 0;
    cur = Math.max(0, cur + amount);
    localStorage.setItem('pumpo_water_' + key, cur);
    updateWaterUI();
}

function updateWaterUI() {
    const key = new Date().toISOString().split('T')[0];
    const cur = parseInt(localStorage.getItem('pumpo_water_' + key)) || 0;
    const goal = parseInt(document.getElementById('water-goal').innerText) || 2000;
    document.getElementById('water-current').innerText = cur.toLocaleString('pt-BR');
    document.getElementById('water-bar').style.width = Math.min(100, (cur / goal) * 100) + '%';
    const dropsEl = document.getElementById('water-drops');
    if (dropsEl) {
        const filled = Math.min(8, Math.floor(cur / 250));
        dropsEl.innerHTML = Array.from({ length: 8 }, (_, i) => `<span class="water-drop${i < filled ? ' filled' : ''}">💧</span>`).join('');
    }
}

function abrirCheckin() {
    document.getElementById('modal-checkin').style.display = 'flex';
    document.querySelectorAll('.mood-emoji').forEach(e => e.classList.remove('active'));
    ['checkin-mood','checkin-sono','checkin-peso','checkin-cintura','checkin-feedback'].forEach(id => { const el = document.getElementById(id); if (el) el.value = ""; });
}
function selectMood(el, moodText) {
    document.querySelectorAll('.mood-emoji').forEach(e => e.classList.remove('active'));
    el.classList.add('active'); document.getElementById('checkin-mood').value = moodText;
}
async function enviarCheckin() {
    const peso = document.getElementById('checkin-peso').value, cintura = document.getElementById('checkin-cintura').value, feedback = document.getElementById('checkin-feedback').value, mood = document.getElementById('checkin-mood').value, sono = document.getElementById('checkin-sono').value, btn = document.getElementById('btn-enviar-checkin');
    if (!peso && !feedback && !mood && !sono) return showToast("Preencha ao menos um campo.", "error");
    let feedbackFinal = "";
    if (mood) feedbackFinal += `⚡ Humor: ${mood}\n`; if (sono) feedbackFinal += `😴 Sono: ${sono}\n`; if (cintura) feedbackFinal += `📏 Cintura: ${cintura} cm\n`; if (feedbackFinal && feedback) feedbackFinal += `\n📝 Relato:\n`;
    feedbackFinal += feedback;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Enviando...'; btn.disabled = true;
    try {
        const res = await fetch('/api/public/checkin', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: ALUNO_TOKEN, peso, feedback: feedbackFinal }) });
        if (res.ok) { showToast("Avaliação enviada!", "success"); document.getElementById('modal-checkin').style.display = 'none'; } else { showToast("Erro ao enviar.", "error"); }
    } catch(e) { showToast("Erro de conexão.", "error"); }
    btn.innerHTML = "Enviar Avaliação"; btn.disabled = false;
}

function sugerirSubst(nome, quantidade, medida, qtdTexto) {
    const box = document.getElementById('subst-content');
    document.getElementById('modal-subst').style.display = 'flex';
    box.innerHTML = getSkeletonHTML('geral');
    document.getElementById('btn-copiar-subst').classList.add('hidden');
    fetch('/api/public/substitutos', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: ALUNO_TOKEN, nome, quantidade, medida }) })
    .then(r => r.json())
    .then(data => {
        if (!data.opcoes || !data.opcoes.length) {
            box.innerHTML = `<p class="text-muted" style="margin:0">${esc(data.erro || 'Não encontrei trocas equivalentes para este alimento. Fale com seu treinador.')}</p>`;
            return;
        }
        const fmt = q => String(q).replace('.', ',');
        box.innerHTML = `<p class="subst-orig">No lugar de <b>${esc(qtdTexto)}</b> de ${esc(data.alimento)}, você pode comer:</p>
            <div class="subst-lista">${data.opcoes.map(o => `
              <div class="subst-op"><div><strong>${fmt(o.quantidade)} ${esc(o.unidade)}</strong> de ${esc(o.nome)}
                ${o.gramas && o.unidade !== 'g' ? `<small>(${o.gramas} g)</small>` : ''}</div>
                <span>${o.kcal} kcal · P ${fmt(o.p)} g</span></div>`).join('')}</div>
            <p class="subst-nota">Quantidades equivalentes calculadas pela Tabela TACO. Troca frequente? Combine com seu treinador.</p>`;
        document.getElementById('btn-copiar-subst').classList.remove('hidden');
    }).catch(() => { box.innerHTML = '<span class="text-danger">Sem internet.</span>'; });
}
function copiarSugestao() { navigator.clipboard.writeText(document.getElementById('subst-content').innerText).then(() => showToast('Sugestão copiada!', 'success')); }

function verExecucao(nomeExercicio, video) {
    document.getElementById('modal-exercicio').style.display = 'flex'; document.getElementById('exec-titulo').innerText = nomeExercicio;
    const yt = idYoutube(video);
    if (yt) {
        document.getElementById('exec-content').innerHTML = `<div class="video-box"><iframe src="https://www.youtube-nocookie.com/embed/${yt}?rel=0&playsinline=1" title="${esc(nomeExercicio)}" allow="encrypted-media; picture-in-picture" allowfullscreen loading="lazy"></iframe></div>`;
        return;
    }
    if (/^https:\/\//i.test(video || '')) {
        document.getElementById('exec-content').innerHTML = `<a href="${urlSegura(video)}" target="_blank" rel="noopener" class="btn btn-primary btn-block"><i class="fa-solid fa-circle-play"></i> Abrir vídeo do seu treinador</a>`;
        return;
    }
    const busca = encodeURIComponent(`como fazer ${nomeExercicio} execução correta`);
    document.getElementById('exec-content').innerHTML = `<div class="exec-vazio"><i class="fa-brands fa-youtube"></i>
        <p>Seu treinador ainda não cadastrou um vídeo para este exercício.</p>
        <a href="https://www.youtube.com/results?search_query=${busca}" target="_blank" rel="noopener" class="btn btn-primary btn-block">
        <i class="fa-solid fa-magnifying-glass"></i> Ver vídeos no YouTube</a></div>`;
}

function resetarPrato() {
    ['prato-preview','prato-resultado','btn-analisar-prato','btn-salvar-diario'].forEach(id => document.getElementById(id).classList.add('hidden'));
    document.getElementById('prato-upload-container').style.display = 'block'; document.getElementById('prato-upload-container').innerHTML = '<i class="fa-solid fa-cloud-arrow-up"></i><p>Tirar foto do prato</p><input type="file" id="prato-foto" accept="image/*" capture="environment">';
    currentImageB64 = ""; document.getElementById('prato-foto').addEventListener('change', handleFotoChange);
}

function handleFotoChange(e) {
    const file = e.target.files[0];
    if (!file) return;

    // Esconde o input para o usuário não clicar 2x, mas NÃO destrói o HTML
    e.target.style.display = 'none';

    const container = document.getElementById('prato-upload-container');
    // Adiciona o ícone a carregar sem apagar o conteúdo anterior (crucial para o iOS)
    container.innerHTML += '<div id="spinner-foto" style="margin-top:10px;"><i class="fa-solid fa-spinner fa-spin" style="font-size:2rem; color:#4d7c0f;"></i><p style="margin-top:6px; font-weight:bold; color:#4d7c0f;">Processando a foto...</p></div>';

    try {
        const reader = new FileReader();
        reader.onload = function(ev) {
            const img = new Image();
            img.onload = function() {
                const canvas = document.createElement('canvas');
                const MAX = 800;
                let w = img.width, h = img.height;

                // Redimensionamento inteligente
                if (w > h) { if (w > MAX) { h = h * MAX / w; w = MAX; } }
                else { if (h > MAX) { w = w * MAX / h; h = MAX; } }

                canvas.width = w; canvas.height = h;
                canvas.getContext('2d').drawImage(img, 0, 0, w, h);

                // Compressão a 60% (Qualidade perfeita para IA, peso minúsculo)
                currentImageB64 = canvas.toDataURL('image/jpeg', 0.6);

                document.getElementById('prato-preview').src = currentImageB64;
                document.getElementById('prato-preview').classList.remove('hidden');
                container.style.display = 'none';
                document.getElementById('btn-analisar-prato').classList.remove('hidden');

                // Limpa o spinner extra criado
                const spinner = document.getElementById('spinner-foto');
                if(spinner) spinner.remove();
            };
            img.src = ev.target.result;
        };

        reader.onerror = function() {
            showToast("Falha ao ler a foto. Tente novamente.", "error");
            resetarPrato();
        };

        // Lê a imagem
        reader.readAsDataURL(file);

    } catch (err) {
        showToast("Erro de memória. Tire a foto novamente.", "error");
        resetarPrato();
    }
}

let ultimaAnalisePrato = '';
function analisarPrato() {
    if (!currentImageB64) return showToast('Tire uma foto primeiro.', 'error');
    const btn = document.getElementById('btn-analisar-prato');
    const voltar = () => { btn.innerHTML = '<i class="fa-solid fa-brain"></i> Analisar Macros'; btn.disabled = false; };
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Analisando...'; btn.disabled = true;
    fetch('/api/public/ia/analisar_prato', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: ALUNO_TOKEN, imagem: currentImageB64 }) })
    .then(r => r.json()).then(data => {
        if (!data.resposta) { showToast(data.erro || 'Erro.', 'error'); return voltar(); }
        ultimaAnalisePrato = data.resposta;
        const box = document.getElementById('prato-resultado');
        if (!data.itens || !data.itens.length) {
            box.innerHTML = `<p style="margin:0">${esc(data.comentario || 'Não reconheci alimentos nesta foto.')}</p>`;
        } else {
            const t = data.total, pl = data.planejada;
            const pct = pl && pl.kcal ? Math.round(t.kcal / pl.kcal * 100) : null;
            box.innerHTML = `
              <div class="prato-total"><strong>${Math.round(t.kcal)}</strong><span>kcal</span>
                <em>P ${Math.round(t.p)} g · C ${Math.round(t.c)} g · G ${Math.round(t.g)} g</em></div>
              ${pl && pl.kcal ? `<div class="prato-plano"><div class="prato-plano-top"><span>${esc(pl.titulo)} planejado: <b>${pl.kcal} kcal</b></span><b class="${pct > 115 ? 'acima' : pct < 85 ? 'abaixo' : 'ok'}">${pct}%</b></div>
                <div class="prato-barra"><i style="width:${Math.min(pct, 100)}%"></i></div></div>` : ''}
              <ul class="prato-itens">${data.itens.map(i => `<li><span>${esc(i.alimento)} <small>${i.gramas} g${i.fonte === 'estimado' ? ' · estimado' : ''}</small></span><b>${i.kcal} kcal</b></li>`).join('')}</ul>
              ${data.comentario ? `<p class="prato-coment">${esc(data.comentario)}</p>` : ''}
              <p class="prato-nota">Porções estimadas pela foto; calorias pela Tabela TACO. É uma estimativa.</p>`;
        }
        box.classList.remove('hidden');
        document.getElementById('btn-salvar-diario').classList.remove('hidden');
        btn.classList.add('hidden');
    }).catch(() => { showToast('Falha na IA.', 'error'); voltar(); });
}
function salvarNoDiario() {
    const analise = ultimaAnalisePrato || document.getElementById('prato-resultado').innerText, btn = document.getElementById('btn-salvar-diario'); btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Salvando...';
    fetch('/api/public/diario/salvar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: ALUNO_TOKEN, descricao: "Refeição (Foto)", analise_ia: analise, foto: currentImageB64 }) })
    .then(r => { if (r.ok) { showToast('Salvo no diário! ✅', 'success'); document.getElementById('modal-prato').style.display = 'none'; resetarPrato(); } }).catch(() => { showToast('Erro.', 'error'); btn.innerHTML = '<i class="fa-solid fa-save"></i> Salvar Refeição'; });
}

let historicoChat = [];
function enviarParaIA() {
    const input = document.getElementById('ai-prompt'), prompt = input.value.trim(), btn = document.getElementById('btn-enviar-ia'), chatArea = document.getElementById('chat-area');
    if (!prompt) return;
    chatArea.innerHTML += `<div class="chat-bubble-user"><div>${esc(prompt)}</div></div>`; input.value = ''; btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>'; btn.disabled = true; chatArea.scrollTop = chatArea.scrollHeight;
    const typingId = 'typing-' + Date.now(); chatArea.innerHTML += `<div class="chat-bubble-ai" id="${typingId}"><div class="chat-ai-avatar"><i class="fa-solid fa-leaf"></i></div><div class="chat-typing"><span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span></div></div>`; chatArea.scrollTop = chatArea.scrollHeight;
    fetch('/api/public/ia/consultar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: ALUNO_TOKEN, prompt, historico: historicoChat.slice(-8) }) })
    .then(r => r.json()).then(data => {
        document.getElementById(typingId)?.remove();
        if (!data.erro) historicoChat.push({ papel: 'usuario', texto: prompt }, { papel: 'ia', texto: data.resposta });
        const resposta = data.erro ? `<strong class="text-danger">${esc(data.erro)}</strong>` : escQuebras(data.resposta);
        chatArea.innerHTML += `<div class="chat-bubble-ai"><div class="chat-ai-avatar"><i class="fa-solid fa-leaf"></i></div><div>${resposta}</div></div>`;
        btn.innerHTML = '<i class="fa-solid fa-paper-plane"></i>'; btn.disabled = false; chatArea.scrollTop = chatArea.scrollHeight;
    }).catch(() => { document.getElementById(typingId)?.remove(); chatArea.innerHTML += `<div class="text-danger text-center font-0-85 mt-10">Erro na rede.</div>`; btn.innerHTML = '<i class="fa-solid fa-paper-plane"></i>'; btn.disabled = false; chatArea.scrollTop = chatArea.scrollHeight; });
}

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById('ai-prompt')?.addEventListener('keypress', e => { if (e.key === 'Enter') enviarParaIA(); });
    document.getElementById('prato-foto')?.addEventListener('change', handleFotoChange);
    carregarDados();
});