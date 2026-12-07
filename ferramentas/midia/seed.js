// Cria as 5 contas de demonstração (uma por idioma) no banco de .work/ usando as rotas do próprio app.
// Rode com o servidor de ferramentas/midia/servidor.py no ar e o banco zerado:
//   node ferramentas/midia/seed.js
const { execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');
const D = require('./demo');
const { BASE, SENHA, PY, WORK, email, abrirNavegador, novoContexto, estadoArquivo, esperar } = require('./comum');

async function api(page, url, corpo, metodo = 'POST') {
  return page.evaluate(async ([u, c, m]) => {
    const r = await fetch(u, { method: m, headers: { 'Content-Type': 'application/json' }, body: c == null ? undefined : JSON.stringify(c) });
    let j = null; try { j = await r.json(); } catch (e) {}
    return { status: r.status, json: j };
  }, [url, corpo, metodo]);
}

function sql(args) {
  return execFileSync(PY, [path.join(__dirname, 'seed_atividade.py'), ...args], { encoding: 'utf8' });
}

async function montarDieta(page, lang, alunoId) {
  await page.goto(BASE + '/app');
  await page.waitForFunction(() => window.dbAlimentos && Object.keys(dbAlimentos).length > 100, null, { timeout: 20000 }).catch(() => {});
  const versao = {
    refeicoes: D.REFEICOES.map(r => ({
      titulo: r.titulo[lang], horario: r.horario, agua: r.agua,
      alimentos: r.alimentos.map(([nome, qtd, medida]) => ({ nome: lang === 'pt' ? nome : D.ALIMENTOS[nome][lang], quantidade: qtd, medida })),
    })),
    suplementos: '',
  };
  const res = await page.evaluate(async ([id, v]) => {
    const sel = document.getElementById('cliente-selecionado');
    sel.value = String(id); sel.dispatchEvent(new Event('change'));
    await new Promise(r => setTimeout(r, 800));
    renderizarDietaNaTela(v);
    await new Promise(r => setTimeout(r, 300));
    const t = pegarDadosDietaDaTela();
    const nova = { id: Date.now(), data: new Date().toLocaleDateString('pt-BR'), macros: t.macros, refeicoes: t.refeicoes, suplementos: t.suplementos };
    const r = await fetch('/api/dieta/salvar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ aluno_id: id, conteudo: nova }) });
    return { status: r.status, kcal: t.macros };
  }, [alunoId, versao]);
  return res;
}

function ficha(lang) {
  return D.FICHA[lang].map(b => ({ titulo: b.titulo, foco: b.foco, exercicios: b.exercicios.map(([nome, series, reps, rest]) => ({
    nome, series: String(series), reps: String(reps), rest, tech: '', tipo: /bike|bici|单车|バイク|vélo|rad|велосипед|велотренаж|sepeda|साइकिल|বাইক|সাইকেল|دراجة|ergometer/i.test(nome) ? 'cardio' : 'forca', video: '' })) }));
}

(async () => {
  const browser = await abrirNavegador();
  const pedidos = process.argv.slice(2);
  for (const lang of D.IDIOMAS.filter(l => !pedidos.length || pedidos.includes(l))) {
    const arq = estadoArquivo(lang);
    if (fs.existsSync(arq)) fs.unlinkSync(arq);
    const ctx = await novoContexto(browser, { lang });
    const page = await ctx.newPage();
    await page.goto(BASE + '/cadastro');
    let r = await api(page, '/cadastro', { nome: (D.PRO[lang].length < 3 ? D.PRO[lang] + '..' : D.PRO[lang]), email: email(lang), senha: SENHA, whatsapp: '47999990000', tipo: 'comum', aceite: true });
    if (r.status !== 200) {
      r = await api(page, '/login', { username: email(lang), senha: SENHA });
    }
    console.log(lang, 'conta', r.status);
    const orgId = sql(['conta', email(lang), lang, D.PRO[lang]]).trim();
    await ctx.storageState({ path: arq });

    // alunos
    const ids = [];
    for (const [nome, obj, peso] of D.ALUNOS[lang]) {
      await api(page, '/api/org/add_aluno', { nome, objetivo: obj, peso_inicial: peso });
    }
    const lista = (await api(page, '/api/org/listar_alunos', null, 'GET')).json;
    for (const [nome] of D.ALUNOS[lang]) ids.push(lista.find(a => a.nome === nome).id);

    // anamnese da aluna em destaque (dá os avisos no editor e preenche o "Gerar com IA")
    const [nomeK, , pesoK] = D.ALUNOS[lang][0];
    await api(page, `/api/org/anamnese/${ids[0]}`, {
      nascimento: '1994-03-12', sexo: 'Feminino', peso: String(pesoK), altura: '165', cintura: '82', quadril: '104', braco: '30', coxa: '58', bf: '31',
      'meta-peso': '64', doencas: [], intol: ['Lactose'], medicamentos: '', cirurgias: '', lesoes: D.LESAO[lang], ativo: 'Sim', freq: '3x', 'tempo-treino': '60 min',
      local: 'Academia', 'objetivo-principal': 'Emagrecimento / Perda de gordura', prazo: '6 meses', refeicoes: '5', cond: '3', stress: '3', comp: '4',
    });

    // dieta e ficha: a destacada e mais alguns alunos, para os cards terem conteúdo
    const d = await montarDieta(page, lang, ids[0]);
    console.log(lang, 'dieta', d.status, JSON.stringify(d.kcal));
    const hoje = new Date();
    const iso = x => x.toISOString().slice(0, 10);
    const ini = new Date(hoje); ini.setDate(ini.getDate() - 20);
    const fim = new Date(hoje); fim.setDate(fim.getDate() + 40);
    for (const id of ids) {
      await api(page, '/api/treino/salvar', { aluno_id: id, conteudo: { data_salvo: hoje.toLocaleDateString('pt-BR'), ficha: ficha(lang), inicio: iso(ini), fim: iso(fim) } });
    }
    // código de acesso e link do app de cada aluno (e o aparelho já conectado, como quem já entrou no app)
    for (const id of ids) await api(page, `/api/org/acesso_aluno/${id}`, {});
    // atividade (treinos, séries, check-ins, diário, evolução, agenda, mensalidades, financeiro) direto no banco
    sql(['atividade', orgId, lang, JSON.stringify(ids), JSON.stringify(D.TEXTOS[lang]), JSON.stringify(D.PAPEIS),
         JSON.stringify({ nomes: D.FICHA[lang].map(b => b.exercicios.map(e => e[0])), reps: D.FICHA[lang].map(b => b.exercicios) }), JSON.stringify(D.ALUNOS[lang].map(a => a[2]))]);
    console.log(lang, 'ok', ids.length, 'alunos');
    await ctx.close();
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
