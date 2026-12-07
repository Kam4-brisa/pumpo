"""Análise de musculação por aluno, no espírito do intervals.icu adaptado para força:

- Condicionamento, fadiga e forma (carga interna = minutos x esforço da sessão, médias móveis de 42 e 7 dias)
- Curva de força: a melhor carga em cada número de repetições (a "curva de potência" da musculação), recente x anterior
- 1RM estimado (Epley) por exercício, tendência e força relativa ao peso corporal
- Totais por semana, séries por grupo muscular, séries por faixa de repetições e calendário de carga
- Mapa muscular (ideia do openGym): séries da semana, recuperação e grupos sem treino, por grupo muscular
- Equilíbrio de força (ideia do openGym): razões entre movimentos-base, como terra x agachamento e remada x supino
"""
import json
import math
import os
from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify

from db import get_db
from rotas.acesso import pode_aluno

analise_bp = Blueprint('analise', __name__)

PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAIXA_SERIES = (10, 20)  # séries semanais por grupo muscular: faixa usual para hipertrofia
FAIXAS_REPS = (('forca', 'Força (1-5)', 1, 5), ('hipertrofia', 'Hipertrofia (6-12)', 6, 12), ('resistencia', 'Resistência (13+)', 13, 999))
_grupos = None


# Quando o nome não está no catálogo (o personal escreve do jeito dele): palavra-chave -> grupo, na ordem
PALAVRAS_GRUPO = (
    ('triceps', 'Tríceps'), ('frances', 'Tríceps'), ('mergulho', 'Tríceps'), ('rosca', 'Bíceps'), ('biceps', 'Bíceps'),
    ('panturrilha', 'Panturrilha'), ('gemeos', 'Panturrilha'), ('stiff', 'Posterior de coxa'), ('flexora', 'Posterior de coxa'),
    ('terra', 'Posterior de coxa'), ('gluteo', 'Glúteos'), ('hip thrust', 'Glúteos'), ('pelvica', 'Glúteos'), ('abducao', 'Glúteos'),
    ('agachamento', 'Quadríceps'), ('leg press', 'Quadríceps'), ('extensora', 'Quadríceps'), ('afundo', 'Quadríceps'), ('hack', 'Quadríceps'),
    ('bulgaro', 'Quadríceps'), ('supino', 'Peito'), ('crucifixo', 'Peito'), ('peck', 'Peito'), ('crossover', 'Peito'), ('flexao', 'Peito'),
    ('remada', 'Costas'), ('puxada', 'Costas'), ('pulldown', 'Costas'), ('barra fixa', 'Costas'), ('pull', 'Costas'),
    ('desenvolvimento', 'Ombros'), ('elevacao lateral', 'Ombros'), ('elevacao frontal', 'Ombros'), ('ombro', 'Ombros'), ('face pull', 'Ombros'),
    ('encolhimento', 'Costas'), ('abdominal', 'Abdômen e core'), ('prancha', 'Abdômen e core'), ('punho', 'Antebraço'),
)


def _norm(s):
    import unicodedata
    return ' '.join(unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().lower().split())


def grupos_exercicios():
    """Nome do exercício (normalizado) -> grupo muscular, pelo catálogo do app."""
    global _grupos
    if _grupos is None:
        try:
            with open(os.path.join(PASTA, 'static', 'data', 'exercicios.json'), encoding='utf-8') as f:
                _grupos = {_norm(n): g for g, lista in json.load(f).items() for n in lista}
        except (OSError, ValueError):
            _grupos = {}
    return _grupos


def grupo_de(nome):
    n = _norm(nome)
    g = grupos_exercicios().get(n)
    if g:
        return g
    for palavra, grupo in PALAVRAS_GRUPO:
        if palavra in n:
            return grupo
    return 'Outros'


# Grupos que aparecem no mapa do corpo (os do catálogo, menos Funcional e Cardio)
GRUPOS_MAPA = ('Peito', 'Costas', 'Ombros', 'Bíceps', 'Tríceps', 'Antebraço', 'Abdômen e core',
               'Glúteos', 'Quadríceps', 'Posterior de coxa', 'Panturrilha')
# Meia-vida da fadiga (h) por grupo: grupos grandes e com mais dano excêntrico demoram mais para recuperar
# (48-72 h para recuperar quase tudo) que os pequenos (24-36 h).
MEIA_VIDA_H = {'Quadríceps': 48, 'Posterior de coxa': 48, 'Glúteos': 44, 'Costas': 40, 'Peito': 40, 'Ombros': 32,
               'Bíceps': 28, 'Tríceps': 28, 'Antebraço': 24, 'Panturrilha': 24, 'Abdômen e core': 24}
SERIES_REF = 6        # 6 séries de um grupo agora ≈ 63% de fadiga
SEM_TREINO_DIAS = (7, 14)  # até 7 dias: em dia; até 14: faz tempo; depois: esquecido


def _quando(s):
    try:
        return datetime.strptime(str(s)[:16], '%Y-%m-%d %H:%M')
    except ValueError:
        try: return datetime.strptime(str(s)[:10], '%Y-%m-%d')
        except ValueError: return None


def mapa_muscular(conn, aluno_id, agora=None):
    """Por grupo muscular: séries nos últimos 7 dias, fadiga de 0 a 1 e dias desde o último treino.
    Conta séries com ou sem carga (peso do corpo também treina) e isometria (prancha) e só o grupo principal de cada exercício.
    Fadiga: cada série soma 1 (ajustado pelo esforço do treino: PSE 7 = 1; mais forte pesa mais, mais leve pesa menos),
    caindo pela metade a cada MEIA_VIDA_H do grupo; 1 - e^(-soma/6) limita entre 0 e 1.
    pronto_em_h: horas até a fadiga ficar abaixo de 25% (0 = já recuperado)."""
    agora = agora or datetime.now()
    desde = (agora - timedelta(days=60)).strftime('%Y-%m-%d')
    cache, grupos = {}, {g: {'series_7d': 0, 'estimulo': 0.0, 'ultimo': None} for g in GRUPOS_MAPA}
    for r in conn.execute("""SELECT s.data, s.exercicio, c.pse FROM treino_series s LEFT JOIN treinos_concluidos c ON c.id = s.concluido_id
                             WHERE s.aluno_id = ? AND s.data >= ? AND ((s.reps > 0 AND COALESCE(s.tipo, 'forca') = 'forca') OR s.tipo = 'tempo')""", (aluno_id, desde)):
        nome = r['exercicio']
        if nome not in cache:
            cache[nome] = grupo_de(nome)
        g, quando = grupos.get(cache[nome]), _quando(r['data'])
        if not g or not quando:
            continue
        horas = max(0.0, (agora - quando).total_seconds() / 3600)
        peso = min(max(r['pse'] / 7, 0.6), 1.3) if r['pse'] else 1.0
        g['estimulo'] += peso * 0.5 ** (horas / MEIA_VIDA_H[cache[nome]])
        if horas <= 7 * 24:
            g['series_7d'] += 1
        if not g['ultimo'] or quando > g['ultimo']:
            g['ultimo'] = quando
    out = []
    for nome, g in grupos.items():
        fadiga = 1 - math.exp(-g['estimulo'] / SERIES_REF)
        limite = -SERIES_REF * math.log(0.75)  # estímulo que dá 25% de fadiga
        pronto_em = MEIA_VIDA_H[nome] * math.log2(g['estimulo'] / limite) if g['estimulo'] > limite else 0
        dias = (agora.date() - g['ultimo'].date()).days if g['ultimo'] else None
        out.append({'grupo': nome, 'series_7d': g['series_7d'], 'fadiga': round(fadiga, 2), 'pronto_em_h': round(pronto_em),
                    'recuperacao': 'cansado' if fadiga > 0.5 else 'recuperando' if fadiga >= 0.25 else 'pronto',
                    'dias': dias, 'ultimo': g['ultimo'].strftime('%Y-%m-%d') if g['ultimo'] else None,
                    'sem_treino': 'em_dia' if dias is not None and dias <= SEM_TREINO_DIAS[0]
                                  else 'faz_tempo' if dias is not None and dias <= SEM_TREINO_DIAS[1] else 'esquecido'})
    return out


def rm_epley(carga, reps):
    return carga * (1 + reps / 30.0) if reps > 1 else carga


def _dia(s):
    return date.fromisoformat(str(s)[:10])


def _pct(novo, velho):
    return round((novo / velho - 1) * 100, 1) if velho else None


def cargas_corrida(conn, aluno_id, desde):
    """Carga de cada corrida no mesmo critério da musculação (minutos x esforço), para o condicionamento somar os dois."""
    return [{'dia': r['dia'], 'carga': (r['duracao_min'] or (r['distancia_km'] or 0) * 6) * (r['pse'] or 5), 'corrida': True}
            for r in conn.execute("""SELECT substr(data, 1, 10) AS dia, duracao_min, distancia_km, pse FROM corridas
                                     WHERE aluno_id = ? AND data >= ?""", (aluno_id, desde))]


def pmc(sessoes, hoje, dias=180):
    """Condicionamento (42 dias), fadiga (7 dias) e forma (a diferença), dia a dia."""
    carga_dia = {}
    for s in sessoes:
        carga_dia[s['dia']] = carga_dia.get(s['dia'], 0) + s['carga']
    if not carga_dia:
        return {'dias': [], 'atual': None, 'status': None}
    dia = min(_dia(d) for d in carga_dia)
    ctl = atl = 0.0
    serie = []
    while dia <= hoje:
        c = carga_dia.get(dia.isoformat(), 0)
        ctl += (c - ctl) / 42
        atl += (c - atl) / 7
        serie.append({'data': dia.isoformat(), 'carga': round(c), 'condicionamento': round(ctl, 1), 'fadiga': round(atl, 1), 'forma': round(ctl - atl, 1)})
        dia += timedelta(days=1)
    atual = serie[-1]
    semana_passada = serie[-8] if len(serie) >= 8 else serie[0]
    atual = dict(atual, rampa=round(atual['condicionamento'] - semana_passada['condicionamento'], 1))
    razao = atual['forma'] / atual['condicionamento'] if atual['condicionamento'] else 0
    if atual['condicionamento'] < 1: status = {'nivel': 'down', 'texto': 'Sem treinos recentes'}
    elif razao < -0.3: status = {'nivel': 'down', 'texto': 'Fadiga alta: considere aliviar a carga ou dar uma semana leve'}
    elif razao < -0.1: status = {'nivel': 'ok', 'texto': 'Treinando forte: bom para evoluir, de olho na recuperação'}
    elif razao <= 0.25: status = {'nivel': 'up', 'texto': 'Equilibrado: recuperado e treinando'}
    else: status = {'nivel': 'ok', 'texto': 'Descansado: dá para subir o volume'}
    return {'dias': serie[-dias:], 'atual': atual, 'status': status}


# ---------------- equilíbrio de força (ideia do openGym)
# Movimentos-base com barra: reconhecidos pelo nome normalizado. Halter, máquina e Smith ficam de fora (outra escala de carga).
def _sem_variacao(n):
    return not any(p in n for p in ('halter', 'maquina', 'smith', 'sumo', 'romeno', 'hack', 'frontal', 'bulgaro', 'goblet', 'salto', 'inclinado', 'declinado'))

MOVIMENTOS = {
    'agachamento': lambda n: n.startswith('agachamento') and _sem_variacao(n) and (n == 'agachamento' or 'livre' in n or 'barra' in n),
    'terra': lambda n: (n.startswith('levantamento terra') or n == 'terra') and _sem_variacao(n),
    'supino': lambda n: n.startswith('supino reto') and _sem_variacao(n),
    'remada': lambda n: n.startswith('remada curvada') and _sem_variacao(n),
    'desenvolvimento': lambda n: n.startswith('desenvolvimento') and _sem_variacao(n) and ('barra' in n or 'militar' in n),
}
# (de cima, de baixo, faixa usual da razão entre os 1RM estimados): referências aproximadas para quem já treina há algum tempo
PARES = (
    ('terra', 'agachamento', (1.0, 1.4)),
    ('remada', 'supino', (0.7, 1.1)),
    ('desenvolvimento', 'supino', (0.55, 0.8)),
    ('agachamento', 'supino', (1.1, 1.6)),
)
EQUILIBRIO_DIAS = 120  # só cargas recentes: comparar um supino de hoje com um agachamento de um ano atrás não diz nada
EQUILIBRIO_REPS_MAX = 12  # acima disso o 1RM estimado fica pouco confiável


def equilibrio_forca(series, hoje):
    """Razões entre 1RM estimados de movimentos-base (terra x agachamento, remada x supino...) e se estão fora da faixa usual.
    Cada movimento usa o melhor 1RM estimado dos últimos 120 dias, em séries de até 12 repetições."""
    desde = (hoje - timedelta(days=EQUILIBRIO_DIAS)).isoformat()
    melhor, cache = {}, {}
    for s in series:
        if s['dia'] < desde or s['reps'] > EQUILIBRIO_REPS_MAX:
            continue
        nome = s['exercicio']
        if nome not in cache:
            n = _norm(nome)
            cache[nome] = next((m for m, casa in MOVIMENTOS.items() if casa(n)), None)
        mov = cache[nome]
        if mov:
            rm = rm_epley(s['carga'], s['reps'])
            if rm > melhor.get(mov, {}).get('rm', 0):
                melhor[mov] = {'exercicio': nome.strip(), 'rm': round(rm, 1), 'data': s['dia']}
    pares = []
    for de_cima, de_baixo, (lo, hi) in PARES:
        a, b = melhor.get(de_cima), melhor.get(de_baixo)
        if not a or not b:
            continue
        razao = round(a['rm'] / b['rm'], 2)
        pares.append({'par': f'{de_cima}_{de_baixo}', 'de_cima': dict(a, movimento=de_cima), 'de_baixo': dict(b, movimento=de_baixo),
                      'razao': razao, 'faixa': [lo, hi], 'status': 'baixo' if razao < lo else 'alto' if razao > hi else 'ok'})
    return pares


def analisar(conn, aluno_id, hoje=None):
    hoje = hoje or date.today()
    cache_grupo = {}
    peso = None
    for q in ("SELECT peso FROM evolucao WHERE aluno_id = ? AND peso > 0 ORDER BY data DESC, id DESC LIMIT 1",
              "SELECT peso FROM checkins WHERE aluno_id = ? AND peso > 0 ORDER BY id DESC LIMIT 1",
              "SELECT peso_inicial FROM alunos WHERE id = ? AND peso_inicial > 0"):
        r = conn.execute(q, (aluno_id,)).fetchone()
        if r:
            peso = r[0]
            break

    corte = (hoje - timedelta(days=730)).isoformat()
    sessoes = [dict(r) for r in conn.execute(
        """SELECT id, substr(data, 1, 10) AS dia, COALESCE(duracao, 0) AS duracao, pse, COALESCE(dor, 0) AS dor, status
           FROM treinos_concluidos WHERE aluno_id = ? AND data >= ? AND COALESCE(status, '') != 'Descansou' ORDER BY data""", (aluno_id, corte))]
    for s in sessoes:
        # sem tempo ou esforço registrado, assume uma sessão típica (50 min, esforço 6) para a curva não sumir
        s['carga'] = (s['duracao'] or 50) * (s['pse'] or 6)
    series = [dict(r) for r in conn.execute(
        """SELECT concluido_id, substr(data, 1, 10) AS dia, exercicio, carga, reps FROM treino_series
           WHERE aluno_id = ? AND data >= ? AND carga > 0 AND reps > 0 AND COALESCE(tipo, 'forca') = 'forca' ORDER BY data, id""",
        (aluno_id, corte))]
    for s in series:
        if s['exercicio'] not in cache_grupo:
            cache_grupo[s['exercicio']] = grupo_de(s['exercicio'])
        s['grupo'] = cache_grupo[s['exercicio']]

    # ---------------- semanas (12)
    seg = hoje - timedelta(days=hoje.weekday())
    semanas = []
    for w in range(11, -1, -1):
        ini = seg - timedelta(days=7 * w)
        fim = ini + timedelta(days=6)
        de, ate = ini.isoformat(), fim.isoformat()
        ss = [s for s in sessoes if de <= s['dia'] <= ate]
        se = [s for s in series if de <= s['dia'] <= ate]
        pses = [s['pse'] for s in ss if s['pse']]
        por_grupo = {}
        for s in se:
            por_grupo[s['grupo']] = por_grupo.get(s['grupo'], 0) + 1
        semanas.append({'inicio': de, 'sessoes': len(ss), 'minutos': sum(s['duracao'] for s in ss), 'series': len(se),
                        'volume': round(sum(s['carga'] * s['reps'] for s in se)), 'carga': round(sum(s['carga'] for s in ss)),
                        'pse': round(sum(pses) / len(pses), 1) if pses else None, 'dores': sum(s['dor'] for s in ss), 'grupos': por_grupo})

    # ---------------- séries por grupo: últimos 7 dias e média de 4 semanas
    c7, c28 = (hoje - timedelta(days=6)).isoformat(), (hoje - timedelta(days=27)).isoformat()
    g7, g28 = {}, {}
    for s in series:
        if s['dia'] >= c28:
            g28[s['grupo']] = g28.get(s['grupo'], 0) + 1
            if s['dia'] >= c7:
                g7[s['grupo']] = g7.get(s['grupo'], 0) + 1
    grupos_semana = sorted(({'grupo': g, 'semana': g7.get(g, 0), 'media_4sem': round(g28[g] / 4, 1)} for g in g28),
                           key=lambda x: -x['media_4sem'])

    # ---------------- séries por faixa de repetições (4 semanas)
    faixas = [{'faixa': k, 'nome': n, 'series': sum(1 for s in series if s['dia'] >= c28 and a <= s['reps'] <= b)} for k, n, a, b in FAIXAS_REPS]

    # ---------------- exercícios: 1RM, tendência, curva de força
    por_ex = {}
    for s in series:
        por_ex.setdefault(s['exercicio'].strip(), []).append(s)
    c30, c90, c365 = [(hoje - timedelta(days=d)).isoformat() for d in (30, 90, 365)]
    exercicios, recordes = [], []
    for nome, lista in por_ex.items():
        sess = {}
        for s in lista:
            x = sess.setdefault(s['concluido_id'] or s['dia'], {'data': s['dia'], 'carga_max': 0, 'rm_est': 0, 'volume': 0, 'series': 0, 'reps_max': 0})
            x['carga_max'] = max(x['carga_max'], s['carga'])
            x['rm_est'] = max(x['rm_est'], rm_epley(s['carga'], s['reps']))
            x['volume'] += s['carga'] * s['reps']
            x['series'] += 1
        hist = sorted(sess.values(), key=lambda x: x['data'])
        for x in hist:
            x['rm_est'], x['volume'] = round(x['rm_est'], 1), round(x['volume'])
        melhor = 0
        for x in hist:  # recorde de 1RM estimado nos últimos 30 dias
            if x['rm_est'] > melhor * 1.001 and melhor and x['data'] >= c30:
                recordes.append({'exercicio': nome, 'data': x['data'], 'rm_est': x['rm_est'], 'anterior': round(melhor, 1)})
            melhor = max(melhor, x['rm_est'])
        recentes = [x for x in hist if x['data'] >= c30]
        rm_atual = max(x['rm_est'] for x in recentes) if recentes else hist[-1]['rm_est']
        antes = [x for x in hist if (hoje - timedelta(days=58)).isoformat() <= x['data'] < c30]
        rm_antes = max(x['rm_est'] for x in antes) if antes else None
        curva = {}
        for s in lista:
            if s['reps'] > 15:
                continue
            chave = 'recente' if s['dia'] >= c90 else 'anterior' if s['dia'] >= c365 else None
            if chave:
                atual = curva.setdefault(chave, {})
                atual[s['reps']] = max(atual.get(s['reps'], 0), s['carga'])
        exercicios.append({
            'exercicio': nome, 'grupo': lista[0]['grupo'], 'treinos': len(hist), 'ultimo': hist[-1]['data'],
            'carga_atual': hist[-1]['carga_max'], 'rm_atual': round(rm_atual, 1), 'rm_recorde': round(melhor, 1),
            'tendencia_pct': _pct(rm_atual, rm_antes), 'relativo': round(rm_atual / peso, 2) if peso else None,
            'sessoes': hist[-60:],
            'curva': {k: [{'reps': r, 'carga': v[r]} for r in sorted(v)] for k, v in curva.items()},
        })
    exercicios.sort(key=lambda e: (-e['treinos'], e['exercicio']))
    recordes.sort(key=lambda r: r['data'], reverse=True)
    vistos = set()  # só o recorde mais recente de cada exercício
    recordes = [r for r in recordes if not (r['exercicio'] in vistos or vistos.add(r['exercicio']))]

    # ---------------- calendário de carga (1 ano): musculação, corrida e outros exercícios do relógio
    from rotas.saude import cargas_relogio
    corridas = cargas_corrida(conn, aluno_id, corte)
    relogio = cargas_relogio(conn, aluno_id, corte)
    cal = {}
    for s in sessoes + corridas + relogio:
        if s['dia'] >= c365:
            cal[s['dia']] = cal.get(s['dia'], 0) + round(s['carga'])

    # ---------------- comparação: últimas 4 semanas x 4 anteriores
    def periodo(de, ate):
        ss = [s for s in sessoes if de <= s['dia'] <= ate]
        se = [s for s in series if de <= s['dia'] <= ate]
        pses = [s['pse'] for s in ss if s['pse']]
        return {'de': de, 'ate': ate, 'sessoes': len(ss), 'minutos': sum(s['duracao'] for s in ss), 'series': len(se),
                'volume': round(sum(s['carga'] * s['reps'] for s in se)), 'pse': round(sum(pses) / len(pses), 1) if pses else None,
                'dores': sum(s['dor'] for s in ss), 'exercicios': len({s['exercicio'] for s in se})}
    comparar = {'atual': periodo(c28, hoje.isoformat()),
                'anterior': periodo((hoje - timedelta(days=55)).isoformat(), (hoje - timedelta(days=28)).isoformat())}

    return {'peso': peso, 'pmc': pmc(sessoes + corridas + relogio, hoje), 'mapa': mapa_muscular(conn, aluno_id), 'equilibrio': equilibrio_forca(series, hoje), 'total_corridas': len(corridas), 'total_relogio': len(relogio), 'semanas': semanas, 'grupos_semana': grupos_semana, 'faixa_series': FAIXA_SERIES,
            'faixas_reps': faixas, 'exercicios': exercicios, 'recordes': recordes[:12], 'calendario': cal, 'comparar': comparar,
            'total_sessoes': len(sessoes)}


@analise_bp.route('/api/public/analise/<token>')
def api_analise_aluno(token):
    """Versão para o app do aluno: força, recordes e constância (sem forma/fadiga, que é leitura do profissional)."""
    conn = get_db()
    try:
        a = conn.execute("SELECT id FROM alunos WHERE token_compartilhamento = ?", (token,)).fetchone() if token else None
        if not a:
            return jsonify({'erro': 'Aluno não encontrado.'}), 404
        d = analisar(conn, a['id'])
    finally:
        conn.close()
    hoje = date.today()
    semanas = [s['sessoes'] for s in d['semanas']]
    # semanas seguidas com pelo menos um treino; a semana atual ainda em curso não quebra a sequência
    seq = 0
    for i, n in enumerate(reversed(semanas)):
        if n:
            seq += 1
        elif i:
            break
    c84 = (hoje - timedelta(days=83)).isoformat()
    ex = sorted(d['exercicios'], key=lambda e: (-(e['treinos']), e['exercicio']))[:6]
    return jsonify({
        'total_sessoes': d['total_sessoes'], 'semanas_seguidas': seq, 'semanas': semanas,
        'dias': sorted(k for k in d['calendario'] if k >= c84),
        'recordes': d['recordes'][:5],
        'mapa': d['mapa'], 'faixa_series': d['faixa_series'],
        'exercicios': [{'exercicio': e['exercicio'], 'rm_atual': e['rm_atual'], 'rm_recorde': e['rm_recorde'], 'carga_atual': e['carga_atual'],
                        'tendencia_pct': e['tendencia_pct'], 'serie': [x['rm_est'] for x in e['sessoes'][-12:]]} for e in ex],
    })


@analise_bp.route('/api/analise/<int:aluno_id>')
def api_analise(aluno_id):
    conn = get_db()
    try:
        if not pode_aluno(conn, aluno_id, 'treino'):
            return jsonify({'erro': 'Aluno não encontrado.'}), 404
        nome = conn.execute("SELECT nome FROM alunos WHERE id = ?", (aluno_id,)).fetchone()['nome']
        return jsonify(dict(analisar(conn, aluno_id), nome=nome))
    finally:
        conn.close()
