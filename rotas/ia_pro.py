"""IA no painel do profissional: rascunho de dieta, rascunho de ficha e resumo do aluno.
A IA escolhe; as contas (macros, quantidades) são feitas em rotas/nutri.py."""
import json
import os
import re
import time
from datetime import date, datetime, timedelta

from flask import Blueprint, Response, jsonify, request, session, stream_with_context

from db import get_db, plano_efetivo
from rotas.acesso import contexto, pode_aluno, pode_area
from rotas.ia import ERRO_GENERICO, TIMEOUT_IA, ErroIA, chamar_ia, chamar_ia_stream, falha, idioma_resposta, ler_json
from rotas.nutri import ajustar, base_alimentos, completar
from rotas.saude import contexto_ia, texto_ia

ia_pro_bp = Blueprint('ia_pro', __name__)

LIMITES_PRO = {'free': int(os.environ.get("FREE_LIMITE_IA_PRO_DIA", "5")), 'pago': int(os.environ.get("PAGO_LIMITE_IA_PRO_DIA", "150"))}
# Rascunhos mandam o catálogo inteiro e o modelo pode "pensar" antes: dá mais tempo que o chat
TIMEOUT_GERAR = max(TIMEOUT_IA * 3, 120)
PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _abrir(area):
    """Conexão + contexto do profissional + permissão da área + limite diário da conta. Devolve (conn, ctx, erro)."""
    conn = get_db()
    ctx = contexto(conn)
    if not ctx or not pode_area(ctx, area):
        conn.close()
        return None, None, (jsonify({'erro': 'Acesso negado.'}), 403)
    org = conn.execute("SELECT plano, vencimento FROM usuarios WHERE id = ?", (ctx['org_id'],)).fetchone()
    plano = plano_efetivo(org['plano'] if org else None, org['vencimento'] if org else None)
    limite = LIMITES_PRO[plano]
    # só gerações que deram certo contam: erro da IA não gasta o limite
    usados = conn.execute("SELECT COUNT(*) FROM ia_registro WHERE org_id = ? AND data = ? AND aluno_id IS NULL AND usuario_id IS NOT NULL AND ok = 1",
                          (ctx['org_id'], date.today().isoformat())).fetchone()[0]
    if usados >= limite:
        conn.close()
        return None, None, (jsonify({'erro': f'Você já usou as {limite} gerações com IA de hoje. O limite renova amanhã.',
                                     'limite_ia': limite, 'gratis': plano == 'free'}), 429)
    return conn, ctx, None


def _registro(ctx, recurso):
    return {'recurso': recurso, 'org_id': ctx['org_id'], 'usuario_id': session.get('user_id')}


def _txt(v, n=300):
    return str(v or '').strip()[:n]


def _str_json(s):
    try:
        return json.loads(f'"{s}"')
    except ValueError:
        return s


def _gerar_ao_vivo(sistema, pedido, registro, progresso, finalizar):
    """Resposta em NDJSON, uma linha por evento, para a tela mostrar o rascunho sendo montado:
    {"t":"pensando"} | {"t":"grupo"|"foco"|"item","nome":...} | {"t":"fim",...resultado} | {"t":"erro","erro":...}"""
    recurso = registro['recurso']

    def linha(ev):
        return json.dumps(ev, ensure_ascii=False) + '\n'

    def gerar():
        buf, ultimo_pensando = '', 0
        try:
            yield linha({'t': 'inicio'})
            for tipo, trecho in chamar_ia_stream(sistema, [{'papel': 'usuario', 'texto': pedido}], formato_json=True,
                                                 timeout=TIMEOUT_GERAR, registro=registro):
                if tipo == 'pensando':
                    if time.time() - ultimo_pensando > 1.5:  # só um sinal de vida, sem mandar o raciocínio
                        ultimo_pensando = time.time()
                        yield linha({'t': 'pensando'})
                    continue
                buf += trecho
                for ev in progresso(buf):
                    yield linha(ev)
            yield linha({'t': 'fim', **finalizar(ler_json(buf))})
        except ValueError as e:  # a IA respondeu, mas não deu para montar nada
            print(f"Erro IA [{recurso}]:", e, buf[:300])
            yield linha({'t': 'erro', 'erro': str(e)})
        except Exception as e:
            print(f"Erro IA [{recurso}]:", e)
            demorou = isinstance(e, ErroIA) and str(e) == 'timeout'
            yield linha({'t': 'erro', 'erro': 'A IA demorou demais para responder. Tente de novo.' if demorou else ERRO_GENERICO})

    return Response(stream_with_context(gerar()), mimetype='application/x-ndjson',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


def _num(v, minimo, maximo):
    try:
        x = float(str(v).replace(',', '.'))
    except (TypeError, ValueError):
        return None
    return x if minimo <= x <= maximo else None


# ------------------------------------------------------------------ dieta
INSTRUCAO_DIETA = """Você monta rascunhos de plano alimentar para nutricionistas e personal trainers no Brasil.
Use SOMENTE alimentos da lista fornecida, referenciados pelo número (id). Monte refeições realistas e culturalmente
brasileiras (café com pão/ovos/frutas, almoço com arroz/feijão/proteína/salada, lanches práticos), variadas e fáceis
de seguir. Respeite restrições e preferências. Prefira a medida caseira listada (unidade, fatia, colher...) com
quantidades simples (0.5, 1, 1.5, 2...); use "g" só quando não houver medida adequada.
Monte porções que somem perto da meta (uns 15% para mais ou para menos), com a proteína espalhada no dia.
O sistema faz o ajuste fino das quantidades depois, então não precisa acertar na exata.
Escreva "titulo" e "observacoes" em {idioma}. As medidas ficam exatamente como na lista.
Responda só com JSON:
{"refeicoes": [{"titulo": "Café da manhã", "horario": "07:00", "itens": [{"id": 12, "qtd": 2, "medida": "unidade"}]}],
 "observacoes": "até 3 orientações curtas para o aluno (hidratação, preparo, trocas)"}"""


@ia_pro_bp.route('/api/ia/dieta/rascunho', methods=['POST'])
def rascunho_dieta():
    d = request.get_json(silent=True) or {}
    kcal = _num(d.get('kcal'), 800, 6000)
    prot = _num(d.get('proteina'), 20, 400)
    n_ref = int(_num(d.get('refeicoes'), 2, 8) or 5)
    if not kcal:
        return jsonify({'erro': 'Informe a meta de calorias (entre 800 e 6000 kcal).'}), 400
    conn, ctx, erro = _abrir('dieta')
    if erro:
        return erro
    aluno_txt = ''
    if d.get('aluno_id') and pode_aluno(conn, d['aluno_id'], 'dieta', ctx):
        a = conn.execute("SELECT nome, objetivo, peso_inicial FROM alunos WHERE id = ?", (d['aluno_id'],)).fetchone()
        if a:
            aluno_txt = f"Aluno: objetivo {a['objetivo'] or 'não informado'}, peso {a['peso_inicial'] or '?'} kg.\n"
        aluno_txt += texto_ia(conn, int(d['aluno_id']))
    base = base_alimentos(conn, [session.get('user_id'), ctx['org_id']])
    conn.close()

    # catálogo enxuto: alimentos com medida caseira (comuns) + os do próprio personal
    lista = [a for a in base.values() if a['medidas'] or a['grupo'] == 'Meus alimentos']
    lista.sort(key=lambda a: (a['grupo'], a['nome']))
    ids = {i + 1: a['nome'] for i, a in enumerate(lista)}
    catalogo = '\n'.join(
        f"{i}|{a['nome']}|{round(a['kcal'] * 100 / (a['porcao'] or 100))}kcal P{round(a['p'] * 100 / (a['porcao'] or 100))} por 100{a['unidade']}"
        f"|medidas: {', '.join(m['nome'] for m in a['medidas'][:5]) or a['unidade']}"
        for i, a in zip(ids, lista))
    pedido = (f"{aluno_txt}Meta: {round(kcal)} kcal" + (f", {round(prot)} g de proteína" if prot else '') + f", {n_ref} refeições.\n"
              f"Restrições: {_txt(d.get('restricoes')) or 'nenhuma'}.\nPreferências/rotina: {_txt(d.get('preferencias'), 500) or 'nenhuma'}.\n\n"
              f"ALIMENTOS (id|nome|kcal e proteína|medidas):\n{catalogo}")
    def progresso(buf, visto=[0]):
        """Refeições e alimentos que já chegaram completos no texto, para a tela ir mostrando."""
        eventos = []
        for i, m in enumerate(re.finditer(r'"titulo"\s*:\s*"((?:[^"\\]|\\.)*)"|"id"\s*:\s*(\d+)\s*[,}]', buf)):
            if i < visto[0]:
                continue
            visto[0] = i + 1
            if m.group(1) is not None:
                eventos.append({'t': 'grupo', 'nome': _txt(_str_json(m.group(1)), 60)})
            elif ids.get(int(m.group(2))):
                eventos.append({'t': 'item', 'nome': ids[int(m.group(2))]})
        return eventos

    def finalizar(r):
        refeicoes = []
        for ref in (r.get('refeicoes') or [])[:8]:
            alimentos = []
            for x in (ref.get('itens') or [])[:12]:
                try:
                    nome = ids.get(int(x.get('id')))
                except (TypeError, ValueError):
                    nome = None
                if not nome:
                    continue
                medidas = [m['nome'] for m in base[nome]['medidas']]
                medida = x.get('medida') if x.get('medida') in medidas else (medidas[0] if medidas and x.get('medida') not in ('g', 'ml') else '')
                qtd = _num(x.get('qtd'), 0.1, 2000) or (1 if medida else 100)
                alimentos.append({'nome': nome, 'quantidade': qtd, 'medida': medida})
            if alimentos:
                refeicoes.append({'titulo': _txt(ref.get('titulo'), 60) or 'Refeição', 'horario': _txt(ref.get('horario'), 5), 'agua': '', 'alimentos': alimentos})
        if not refeicoes:
            raise ValueError('A IA não conseguiu montar a dieta. Tente de novo ou mude as preferências.')
        ajustar(base, refeicoes, kcal, prot)
        tot = completar(base, refeicoes)
        return {'refeicoes': refeicoes, 'suplementos': _txt(r.get('observacoes'), 600), 'totais': tot}

    return _gerar_ao_vivo(INSTRUCAO_DIETA.replace('{idioma}', idioma_resposta()), pedido, _registro(ctx, 'dieta_rascunho'), progresso, finalizar)


# ------------------------------------------------------------------ treino
INSTRUCAO_TREINO = """Você monta rascunhos de ficha de musculação para personal trainers no Brasil.
Prefira exercícios da lista fornecida (use o nome exatamente como está). Divida os treinos de forma coerente com o
número de dias (ex.: 2 dias = AB full body/superior-inferior; 3 = ABC; 4 = ABCD ou superior/inferior 2x; 5+ = divisão por grupos).
Ajuste volume, repetições e descanso ao objetivo e ao nível. Respeite lesões/restrições e o local/equipamentos.
Técnica/obs: curta e útil (ou vazia). Cardio: series = tempo em minutos, reps = distância ou "-", rest = intensidade (ex.: "Z2").
Isometria (prancha etc.): "tipo": "tempo" e reps = segundos (ex.: "30-45").
Escreva "titulo", "foco", "tech" e "observacoes" em {idioma}. Nomes de exercícios da lista ficam exatamente como estão;
exercício fora da lista vai com nome em {idioma}.
Responda só com JSON:
{"treinos": [{"titulo": "Treino A", "foco": "Peito, ombro e tríceps",
  "exercicios": [{"nome": "Supino reto com barra", "series": "4", "reps": "8-10", "rest": "90s", "tech": "", "tipo": "forca"}]}],
 "observacoes": "até 2 frases para o personal (progressão, aquecimento)"}"""


@ia_pro_bp.route('/api/ia/treino/rascunho', methods=['POST'])
def rascunho_treino():
    d = request.get_json(silent=True) or {}
    dias = int(_num(d.get('dias'), 1, 7) or 3)
    conn, ctx, erro = _abrir('treino')
    if erro:
        return erro
    aluno_txt = ''
    if d.get('aluno_id') and pode_aluno(conn, d['aluno_id'], 'treino', ctx):
        a = conn.execute("SELECT objetivo, peso_inicial FROM alunos WHERE id = ?", (d['aluno_id'],)).fetchone()
        if a and a['objetivo']:
            aluno_txt = f"Objetivo cadastrado do aluno: {a['objetivo']}.\n"
        aluno_txt += texto_ia(conn, int(d['aluno_id']))
    conn.close()
    with open(os.path.join(PASTA, 'static', 'data', 'exercicios.json'), encoding='utf-8') as f:
        catalogo = json.load(f)
    grupos = {n.lower(): g for g, lista in catalogo.items() for n in lista}
    pedido = (f"{aluno_txt}Objetivo: {_txt(d.get('objetivo'), 80) or 'hipertrofia'}. Nível: {_txt(d.get('nivel'), 40) or 'intermediário'}.\n"
              f"Dias por semana: {dias}. Duração por treino: {_txt(d.get('duracao'), 20) or '60'} min.\n"
              f"Local/equipamentos: {_txt(d.get('local'), 120) or 'academia completa'}.\n"
              f"Lesões/restrições: {_txt(d.get('restricoes')) or 'nenhuma'}.\nObservações: {_txt(d.get('preferencias'), 400) or 'nenhuma'}.\n\n"
              "EXERCÍCIOS DISPONÍVEIS:\n" + '\n'.join(f"{g}: {', '.join(l)}" for g, l in catalogo.items()))
    def progresso(buf, visto=[0]):
        """Treinos e exercícios que já chegaram completos no texto, para a tela ir mostrando."""
        eventos = []
        for i, m in enumerate(re.finditer(r'"(titulo|foco|nome)"\s*:\s*"((?:[^"\\]|\\.)*)"', buf)):
            if i < visto[0]:
                continue
            visto[0] = i + 1
            valor = _txt(_str_json(m.group(2)), 80)
            if m.group(1) == 'titulo':
                eventos.append({'t': 'grupo', 'nome': valor})
            elif m.group(1) == 'foco':
                eventos.append({'t': 'foco', 'nome': valor})
            elif valor:
                eventos.append({'t': 'item', 'nome': valor})
        return eventos

    def finalizar(r):
        ficha = []
        for t in (r.get('treinos') or [])[:7]:
            exs = []
            for e in (t.get('exercicios') or [])[:14]:
                nome = _txt(e.get('nome'), 80)
                if not nome:
                    continue
                cardio = e.get('tipo') == 'cardio' or grupos.get(nome.lower()) == 'Cardio'
                exs.append({'nome': nome, 'series': _txt(e.get('series'), 10), 'reps': _txt(e.get('reps'), 20), 'rest': _txt(e.get('rest'), 20),
                            'tech': _txt(e.get('tech'), 80), 'video': '',
                            'tipo': 'cardio' if cardio else 'tempo' if e.get('tipo') == 'tempo' else 'forca'})
            if exs:
                ficha.append({'titulo': _txt(t.get('titulo'), 40) or 'Treino', 'foco': _txt(t.get('foco'), 60), 'exercicios': exs})
        if not ficha:
            raise ValueError('A IA não conseguiu montar a ficha. Tente de novo.')
        return {'ficha': ficha, 'observacoes': _txt(r.get('observacoes'), 400)}

    return _gerar_ao_vivo(INSTRUCAO_TREINO.replace('{idioma}', idioma_resposta()), pedido, _registro(ctx, 'treino_rascunho'), progresso, finalizar)


# ------------------------------------------------------------------ corrida
INSTRUCAO_CORRIDA = """Você monta rascunhos de planilha de corrida para treinadores de corrida e personal trainers no Brasil.
Use os dados reais do aluno (volume das últimas semanas, maior corrida recente, pace, previsões e ritmos calculados) para
começar do nível atual dele: a 1ª semana fica perto do volume médio recente e o volume sobe no máximo ~10% por semana,
com uma semana mais leve (-20 a -30%) a cada 3 ou 4. Sem histórico, comece conservador para o nível informado.
Distribua as sessões nos dias pedidos, com o longão no dia indicado e nunca dois treinos fortes (intervalado, ritmo, subida, prova)
em dias seguidos. Se houver prova, termine com polimento (volume menor nas 1-2 últimas semanas) e a prova no dia certo.
Tipos permitidos: rodagem, regenerativo, longao, intervalado, tempo, fartlek, subida, prova, descanso.
dia: 0 = segunda ... 6 = domingo. Use os ritmos calculados quando existirem (pace no formato "5:30" ou faixa "5:30-5:45").
"descricao": como fazer, curto e prático (aquecimento, blocos, recuperação). Escreva "foco", "descricao" e "observacoes" em {idioma}.
Responda só com JSON, com "foco" antes de "sessoes" em cada semana:
{"objetivo": "resumo do objetivo", "semanas": [{"foco": "Base aeróbica",
  "sessoes": [{"dia": 1, "tipo": "rodagem", "distancia_km": 6, "duracao_min": null, "pace": "6:10-6:30", "descricao": "Leve, conversando"}]}],
 "observacoes": "até 2 frases para o treinador"}"""


@ia_pro_bp.route('/api/ia/corrida/rascunho', methods=['POST'])
def rascunho_corrida():
    from rotas.corrida import TIPOS, analise, corridas_do_aluno, historico, limpar_versao, planilha_vigente
    d = request.get_json(silent=True) or {}
    n_sem = int(_num(d.get('semanas'), 2, 20) or 8)
    dias = [int(x) for x in (d.get('dias') or []) if str(x).isdigit() and 0 <= int(x) <= 6][:7] or [1, 3, 5, 6]
    longao = _num(d.get('dia_longao'), 0, 6)
    longao = 6 if longao is None else int(longao)
    if longao not in dias:
        dias.append(longao)
    conn, ctx, erro = _abrir('treino')
    if erro:
        return erro
    dados = {}
    if d.get('aluno_id') and pode_aluno(conn, d['aluno_id'], 'treino', ctx):
        aluno_id = int(d['aluno_id'])
        a = conn.execute("SELECT objetivo, peso_inicial FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
        corridas = corridas_do_aluno(conn, aluno_id, 200)
        an = analise(corridas, planilha_vigente(historico(conn, aluno_id)))
        dados = {'objetivo_cadastrado': a['objetivo'] if a else None, 'peso_kg': a['peso_inicial'] if a else None}
        if an:
            dados.update({k: an[k] for k in ('semanas', 'media_semanal', 'longao_4sem', 'pace_30d', 'fc_media_30d', 'pse_medio_30d',
                                             'previsoes', 'ritmos', 'aderencia')})
            dados['ultimas_corridas'] = [{k: c[k] for k in ('data', 'distancia_km', 'duracao_min', 'fc_media', 'pse')} for c in corridas[:12]]
        else:
            dados['historico'] = 'sem corridas registradas'
    conn.close()
    nomes = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
    pedido = (f"Objetivo: {_txt(d.get('objetivo'), 160) or 'melhorar o condicionamento'}.\n"
              f"Prova: {_txt(d.get('prova'), 20) or 'nenhuma'}. Nível: {_txt(d.get('nivel'), 40) or 'intermediário'}.\n"
              f"Semanas: {n_sem}. Dias de treino: {', '.join(f'{nomes[x]} ({x})' for x in sorted(set(dias)))}. Longão: {nomes[longao]} ({longao}).\n"
              f"Lesões/restrições: {_txt(d.get('restricoes')) or 'nenhuma'}.\nObservações: {_txt(d.get('preferencias'), 400) or 'nenhuma'}.\n\n"
              f"DADOS DO ALUNO:\n{json.dumps(dados, ensure_ascii=False, default=str)}")
    rotulo = {k: v.split(' (')[0] for k, v in TIPOS.items()}

    def progresso(buf, visto=[0], semana=[0]):
        eventos = []
        for i, m in enumerate(re.finditer(r'"foco"\s*:\s*"((?:[^"\\]|\\.)*)"|\{[^{}]*"dia"[^{}]*\}', buf)):
            if i < visto[0]:
                continue
            visto[0] = i + 1
            if m.group(1) is not None:
                semana[0] += 1
                foco = _txt(_str_json(m.group(1)), 60)
                eventos.append({'t': 'grupo', 'nome': f"Semana {semana[0]}" + (f": {foco}" if foco else '')})
                continue
            try:
                s = json.loads(m.group(0))
                dia = nomes[int(s.get('dia'))][:3].capitalize()
            except (ValueError, TypeError, IndexError):
                continue
            medida = f" {s['distancia_km']:g} km" if isinstance(s.get('distancia_km'), (int, float)) and s['distancia_km'] else ''
            eventos.append({'t': 'item', 'nome': f"{dia} · {rotulo.get(s.get('tipo'), 'Rodagem')}{medida}"})
        return eventos

    def finalizar(r):
        versao = limpar_versao({'semanas': (r.get('semanas') or [])[:n_sem], 'objetivo': r.get('objetivo') or d.get('objetivo')})
        if not any(s['sessoes'] for s in versao['semanas']):
            raise ValueError('A IA não conseguiu montar a planilha. Tente de novo.')
        return {'semanas': versao['semanas'], 'objetivo': versao['objetivo'], 'observacoes': _txt(r.get('observacoes'), 400)}

    return _gerar_ao_vivo(INSTRUCAO_CORRIDA.replace('{idioma}', idioma_resposta()), pedido, _registro(ctx, 'corrida_rascunho'), progresso, finalizar)


# ------------------------------------------------------------------ resumo do aluno
INSTRUCAO_RESUMO = """Você ajuda personal trainers e nutricionistas a acompanhar alunos. Com os dados dos últimos 14 dias,
escreva um resumo objetivo em {idioma}. Não invente dados: se algo não aparece, diga que não há registro.
Aponte o que merece atenção (faltas, dor, esforço muito alto ou baixo, peso fora do esperado para o objetivo, ficha
vencida, fadiga alta, força caindo, grupo muscular com poucas ou muitas séries, salto de volume na corrida, passos do relógio
caindo, pouco movimento fora do treino) e sugira ações
práticas que o profissional pode tomar. Cite números (1RM estimado, %, séries, km) quando ajudarem. Não dê diagnóstico médico.
Responda só com JSON:
{"resumo": "2 a 3 frases", "destaques": ["pontos positivos"], "alertas": ["o que merece atenção"], "acoes": ["ações sugeridas"],
 "mensagem_aluno": "mensagem curta e motivadora que o profissional pode mandar para o aluno"}"""


@ia_pro_bp.route('/api/ia/resumo_aluno/<int:aluno_id>')
def resumo_aluno(aluno_id):
    from rotas.personal import ficha_vigente, sugestoes_carga
    conn, ctx, erro = _abrir('clinico')  # usa check-ins e relatos de dor
    if erro:
        return erro
    if not pode_aluno(conn, aluno_id, 'clinico', ctx):
        conn.close()
        return jsonify({'erro': 'Aluno não encontrado.'}), 404
    corte = (date.today() - timedelta(days=14)).isoformat()
    a = dict(conn.execute("SELECT nome, objetivo, peso_inicial FROM alunos WHERE id = ?", (aluno_id,)).fetchone())
    treinos = [dict(r) for r in conn.execute("""SELECT substr(data, 1, 10) AS data, treino_nome, status, pse, dor, dor_local, obs, duracao
                                                  FROM treinos_concluidos WHERE aluno_id = ? AND data >= ? ORDER BY id""", (aluno_id, corte))]
    ultimo = conn.execute("SELECT MAX(data) FROM treinos_concluidos WHERE aluno_id = ?", (aluno_id,)).fetchone()[0]
    checkins = [dict(r) for r in conn.execute("SELECT substr(data, 1, 10) AS data, peso, substr(feedback, 1, 300) AS feedback FROM checkins WHERE aluno_id = ? AND data >= ? ORDER BY id",
                                              (aluno_id, corte))]
    evol = [dict(r) for r in conn.execute("SELECT data, peso, bf FROM evolucao WHERE aluno_id = ? ORDER BY data DESC LIMIT 4", (aluno_id,))]
    diario = conn.execute("SELECT COUNT(*) FROM diario_alimentar WHERE aluno_id = ? AND data >= ?", (aluno_id, corte)).fetchone()[0]
    row = conn.execute("SELECT conteudo_json FROM treinos WHERE aluno_id = ?", (aluno_id,)).fetchone()
    vig = {}
    if row:
        try:
            vig = ficha_vigente(json.loads(row['conteudo_json'])) or {}
        except (ValueError, TypeError):
            vig = {}
    cargas = sugestoes_carga(conn, aluno_id)
    # análise de força e condicionamento (mesmos números da tela Análise de treino) e da corrida
    from rotas.analise import analisar
    from rotas.corrida import analise as analise_corrida, corridas_do_aluno, historico as hist_corrida, planilha_vigente
    an = analisar(conn, aluno_id)
    an_corrida = analise_corrida(corridas_do_aluno(conn, aluno_id, 200), planilha_vigente(hist_corrida(conn, aluno_id)))
    relogio = contexto_ia(conn, aluno_id)
    conn.close()
    for t in treinos:
        for k in ('obs', 'dor_local'):
            t[k] = _txt(t.get(k), 200)
    dados = {
        'hoje': date.today().isoformat(), 'aluno': {'objetivo': a['objetivo'], 'peso_inicial': a['peso_inicial']},
        'ultimo_treino': ultimo[:10] if ultimo else None, 'treinos_14_dias': treinos, 'checkins_14_dias': checkins,
        'medicoes_recentes': evol, 'fotos_de_refeicao_14_dias': diario,
        'ficha': {'treinos': [t.get('titulo') for t in vig.get('ficha') or []], 'inicio': vig.get('inicio'), 'fim': vig.get('fim')},
        'sugestoes_de_carga': cargas,
        'forma': {'condicionamento_fadiga_forma': an['pmc']['atual'], 'leitura': (an['pmc']['status'] or {}).get('texto')} if an['pmc']['atual'] else None,
        'forca_por_exercicio': [{k: e[k] for k in ('exercicio', 'rm_atual', 'rm_recorde', 'tendencia_pct', 'relativo', 'ultimo')} for e in an['exercicios'][:8]],
        'recordes_30_dias': an['recordes'][:5],
        'series_por_grupo_semana': an['grupos_semana'], 'series_por_faixa_de_reps_4_semanas': an['faixas_reps'],
        'ultimas_4_semanas_x_anteriores': an['comparar'],
        'relogio': relogio,
        'corrida': {k: an_corrida[k] for k in ('media_semanal', 'longao_4sem', 'pace_30d', 'pace_30d_anterior', 'aderencia', 'avisos', 'previsoes', 'eficiencia')} if an_corrida else None,
    }
    ctx_reg = _registro(ctx, 'resumo_aluno')
    try:
        r = chamar_ia(INSTRUCAO_RESUMO.replace('{idioma}', idioma_resposta()), [{'papel': 'usuario', 'texto': json.dumps(dados, ensure_ascii=False, default=str)}],
                      formato_json=True, timeout=TIMEOUT_GERAR, registro=ctx_reg)
    except Exception as e:
        return falha(e, recurso='resumo_aluno')
    lista = lambda k: [_txt(x, 240) for x in (r.get(k) or [])[:5] if _txt(x)]
    return jsonify({'nome': a['nome'], 'resumo': _txt(r.get('resumo'), 600), 'destaques': lista('destaques'), 'alertas': lista('alertas'),
                    'acoes': lista('acoes'), 'mensagem_aluno': _txt(r.get('mensagem_aluno'), 400),
                    'numeros': {'treinos': len(treinos), 'ultimo_treino': dados['ultimo_treino'], 'checkins': len(checkins), 'fotos': diario}})


@ia_pro_bp.route('/api/ia/uso')
def uso_ia():
    """Uso da IA da conta nos últimos 30 dias (para acompanhar custo)."""
    conn = get_db()
    ctx = contexto(conn)
    if not ctx or not ctx.get('dono'):
        conn.close()
        return jsonify({'erro': 'Acesso negado.'}), 403
    corte = (date.today() - timedelta(days=30)).isoformat()
    linhas = [dict(r) for r in conn.execute("""SELECT recurso, COUNT(*) AS chamadas, SUM(ok) AS ok, SUM(COALESCE(tokens_entrada, 0)) AS tokens_entrada,
                                               SUM(COALESCE(tokens_saida, 0)) AS tokens_saida, ROUND(AVG(ms)) AS ms_medio
                                               FROM ia_registro WHERE org_id = ? AND data >= ? GROUP BY recurso ORDER BY chamadas DESC""",
                                            (ctx['org_id'], corte))]
    conn.close()
    return jsonify({'desde': corte, 'recursos': linhas})
