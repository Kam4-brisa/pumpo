"""Corrida: planilha semanal montada pelo profissional e corridas feitas pelo aluno.

- Planilha: versões guardadas como a ficha de treino (histórico em JSON). Cada versão tem
  'inicio' (segunda-feira da 1ª semana) e 'semanas', cada uma com as sessões por dia (0 = segunda ... 6 = domingo).
- Corridas: registradas à mão no app do aluno ou importadas do relógio pelo Health Connect (app Android).
  Importação repetida não duplica: cada corrida do relógio tem um id próprio (externo_id).
"""
import json
import re
from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request

from db import get_db
from rotas.acesso import pode_aluno

corrida_bp = Blueprint('corrida', __name__)

TIPOS = {'rodagem': 'Rodagem', 'regenerativo': 'Regenerativo', 'longao': 'Longão', 'intervalado': 'Intervalado',
         'tempo': 'Ritmo (tempo run)', 'fartlek': 'Fartlek', 'subida': 'Subidas', 'prova': 'Prova', 'descanso': 'Descanso'}


def init_tabelas(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS corrida_planilhas (
        aluno_id INTEGER PRIMARY KEY, conteudo_json TEXT NOT NULL, atualizado_em TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS corridas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER NOT NULL, data TEXT NOT NULL,
        distancia_km REAL, duracao_min REAL, fc_media INTEGER, pse INTEGER, obs TEXT,
        fonte TEXT DEFAULT 'manual', origem TEXT, externo_id TEXT, criado_em TEXT)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_corridas_aluno_data ON corridas(aluno_id, data)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_corridas_externo ON corridas(aluno_id, externo_id) WHERE externo_id IS NOT NULL")


# ---------------------------------------------------------------- helpers
def _num(v, minimo, maximo):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return min(max(v, minimo), maximo) if v == v else None


def _data(v):
    v = str(v or '')
    return v if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v) else None


def _segunda(d):
    return d - timedelta(days=d.weekday())


def limpar_versao(v):
    """Aceita só o formato esperado da planilha, com limites de tamanho."""
    inicio = _data(v.get('inicio')) or _segunda(date.today()).isoformat()
    inicio = _segunda(date.fromisoformat(inicio)).isoformat()
    semanas = []
    for s in (v.get('semanas') or [])[:52]:
        sessoes = []
        for x in ((s or {}).get('sessoes') or [])[:14]:
            x = x or {}
            try: dia = int(x.get('dia'))
            except (TypeError, ValueError): continue
            if not 0 <= dia <= 6: continue
            pace = str(x.get('pace') or '').strip()[:15]
            sessoes.append({
                'dia': dia,
                'tipo': x.get('tipo') if x.get('tipo') in TIPOS else 'rodagem',
                'distancia_km': _num(x.get('distancia_km'), 0, 300),
                'duracao_min': _num(x.get('duracao_min'), 0, 1440),
                'pace': pace,
                'descricao': str(x.get('descricao') or '').strip()[:600],
            })
        sessoes.sort(key=lambda x: x['dia'])
        semanas.append({'foco': str((s or {}).get('foco') or '').strip()[:80], 'sessoes': sessoes})
    return {'data_salvo': datetime.now().strftime('%d/%m/%Y %H:%M'), 'inicio': inicio,
            'objetivo': str(v.get('objetivo') or '').strip()[:160], 'semanas': semanas}


def historico(conn, aluno_id):
    row = conn.execute("SELECT conteudo_json FROM corrida_planilhas WHERE aluno_id = ?", (aluno_id,)).fetchone()
    try: return json.loads(row['conteudo_json']) if row else []
    except (TypeError, ValueError): return []


def planilha_vigente(hist, dia=None):
    """Versão mais recente que já começou; se todas são futuras, a primeira delas (o aluno já vê o que vem)."""
    dia = dia or date.today().isoformat()
    validas = [v for v in hist if isinstance(v, dict) and (v.get('inicio') or '') <= dia]
    if validas: return validas[-1]
    return hist[-1] if hist else {}


def sessoes_com_data(versao):
    """Lista plana das sessões com a data de cada uma e o número da semana."""
    if not versao.get('inicio'): return []
    base = date.fromisoformat(versao['inicio'])
    out = []
    for w, s in enumerate(versao.get('semanas') or []):
        for x in s.get('sessoes') or []:
            out.append(dict(x, data=(base + timedelta(days=7 * w + x['dia'])).isoformat(), semana=w + 1, foco=s.get('foco') or ''))
    return out


def corridas_do_aluno(conn, aluno_id, limite=120):
    return [dict(r) for r in conn.execute(
        """SELECT id, data, distancia_km, duracao_min, fc_media, pse, obs, fonte, origem FROM corridas
           WHERE aluno_id = ? ORDER BY data DESC, id DESC LIMIT ?""", (aluno_id, limite))]


def resumo_semanas(versao, corridas):
    """Km planejados x feitos em cada semana da planilha."""
    sessoes = sessoes_com_data(versao)
    if not sessoes: return []
    base = date.fromisoformat(versao['inicio'])
    semanas = []
    for w in range(len(versao.get('semanas') or [])):
        ini, fim = base + timedelta(days=7 * w), base + timedelta(days=7 * w + 6)
        plan = sum(x['distancia_km'] or 0 for x in sessoes if x['semana'] == w + 1)
        feitas = [c for c in corridas if ini.isoformat() <= c['data'][:10] <= fim.isoformat()]
        semanas.append({'semana': w + 1, 'inicio': ini.isoformat(), 'fim': fim.isoformat(), 'planejado_km': round(plan, 1),
                        'feito_km': round(sum(c['distancia_km'] or 0 for c in feitas), 1), 'corridas': len(feitas),
                        'sessoes': sum(1 for x in sessoes if x['semana'] == w + 1 and x['tipo'] != 'descanso')})
    return semanas


def _fmt_pace(seg_km):
    if not seg_km: return None
    s = int(round(seg_km))
    return f"{s // 60}:{s % 60:02d}"


def _fmt_tempo(seg):
    s = int(round(seg))
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return f"{h}h{m:02d}" if h else f"{m}:{s:02d}"


# Ritmo de cada tipo de sessão a partir do pace de 10 km previsto (segundos por km: mínimo e máximo a somar)
RITMOS = {'regenerativo': (90, 120), 'rodagem': (55, 80), 'longao': (45, 75), 'tempo': (10, 20), 'intervalado': (-25, -10), 'fartlek': (-10, 20)}


def eficiencia(validas, hoje):
    """Teste de fadiga sem esforço máximo (ideia do intervals.icu): metros por batimento nas corridas leves.
    Mesmo ritmo com batimento mais alto = cansaço (ou sono ruim, calor, doença); batimento mais baixo = condicionamento subindo.
    Leve = PSE até 5 ou, sem PSE, pace igual ou mais lento que a mediana dos últimos 90 dias. Corridas de 2 km e 12 min ou mais."""
    com_fc = [c for c in validas if c.get('fc_media') and (c['distancia_km'] or 0) >= 2 and (c['duracao_min'] or 0) >= 12
              and hoje - timedelta(days=90) < c['_dia'] <= hoje]
    if len(com_fc) < 4:
        return None
    paces = sorted(c['duracao_min'] / c['distancia_km'] for c in com_fc)
    mediana = paces[len(paces) // 2]
    leves = sorted((c for c in com_fc if (c.get('pse') or 0) and c['pse'] <= 5 or (not c.get('pse') and c['duracao_min'] / c['distancia_km'] >= mediana)),
                   key=lambda c: c['data'])
    pontos = [{'data': c['data'][:10], 'ef': round(c['distancia_km'] * 1000 / (c['duracao_min'] * c['fc_media']), 2),
               'pace': _fmt_pace(c['duracao_min'] * 60 / c['distancia_km']), 'fc': c['fc_media']} for c in leves]
    recentes = [p for p in pontos if p['data'] > (hoje - timedelta(days=21)).isoformat()][-3:]
    base = [p for p in pontos if p['data'] <= (hoje - timedelta(days=21)).isoformat()]
    variacao = None
    if recentes and len(base) >= 2:
        media = lambda l: sum(p['ef'] for p in l) / len(l)
        variacao = round((media(recentes) / media(base) - 1) * 100, 1)
    return {'pontos': pontos[-15:], 'variacao_pct': variacao}


def analise(corridas, versao=None, hoje=None):
    """O que as corridas do aluno dizem: volume, tendência, previsão de provas (Riegel) e ritmos por tipo de treino."""
    hoje = hoje or date.today()
    validas = []
    for c in corridas:
        try: dia = date.fromisoformat(c['data'][:10])
        except (TypeError, ValueError): continue
        validas.append(dict(c, _dia=dia))
    if not validas:
        return None

    seg = _segunda(hoje)
    semanas = []
    for w in range(7, -1, -1):  # 8 semanas, da mais antiga para a atual
        ini = seg - timedelta(days=7 * w)
        doses = [c for c in validas if ini <= c['_dia'] < ini + timedelta(days=7)]
        semanas.append({'inicio': ini.isoformat(), 'km': round(sum(c['distancia_km'] or 0 for c in doses), 1), 'corridas': len(doses)})

    def janela(de, ate):
        return [c for c in validas if hoje - timedelta(days=de) < c['_dia'] <= hoje - timedelta(days=ate)]

    def pace_medio(lista):
        com = [c for c in lista if c['distancia_km'] and c['duracao_min'] and c['distancia_km'] >= 1]
        km = sum(c['distancia_km'] for c in com)
        return (sum(c['duracao_min'] for c in com) * 60 / km) if km else None

    ult28, ant28 = janela(28, 0), janela(56, 28)
    km28, km_ant = sum(c['distancia_km'] or 0 for c in ult28), sum(c['distancia_km'] or 0 for c in ant28)
    pace30, pace_ant = pace_medio(janela(30, 0)), pace_medio(janela(60, 30))
    longao = max([c['distancia_km'] or 0 for c in ult28] or [0])
    fcs = [c['fc_media'] for c in janela(30, 0) if c.get('fc_media')]
    pses = [c['pse'] for c in janela(30, 0) if c.get('pse')]

    # Previsão pela melhor corrida dos últimos 90 dias (Riegel: T2 = T1 x (D2/D1)^1.06), só com corridas de 3 km ou mais
    melhor = None
    for c in janela(90, 0):
        if (c['distancia_km'] or 0) >= 3 and c['duracao_min']:
            t10 = c['duracao_min'] * 60 * (10 / c['distancia_km']) ** 1.06
            if not melhor or t10 < melhor[0]:
                melhor = (t10, c)
    previsoes, ritmos, base = [], {}, None
    if melhor:
        t10, c = melhor
        base = {'data': c['data'][:10], 'distancia_km': c['distancia_km'], 'tempo': _fmt_tempo(c['duracao_min'] * 60)}
        for nome, km in (('5 km', 5), ('10 km', 10), ('21 km', 21.0975), ('42 km', 42.195)):
            t = t10 * (km / 10) ** 1.06
            previsoes.append({'prova': nome, 'tempo': _fmt_tempo(t), 'pace': _fmt_pace(t / km)})
        p10 = t10 / 10
        ritmos = {k: f"{_fmt_pace(p10 + a)}–{_fmt_pace(p10 + b)}" for k, (a, b) in RITMOS.items()}

    # Semana atual comparada à média das 4 anteriores (salto grande de volume aumenta o risco de lesão)
    media4 = sum(s['km'] for s in semanas[3:7]) / 4
    atual = semanas[-1]['km']
    razao = atual / media4 if media4 else None

    avisos = []
    if razao and razao > 1.3 and atual >= 8:
        avisos.append({'nivel': 'alerta', 'texto': f"Volume desta semana {round((razao - 1) * 100)}% acima da média das 4 anteriores. Cuidado com lesão."})
    if km_ant and km28 < km_ant * 0.6:
        avisos.append({'nivel': 'aviso', 'texto': f"Volume caiu {round((1 - km28 / km_ant) * 100)}% nas últimas 4 semanas."})
    if pace30 and pace_ant and abs(pace30 - pace_ant) >= 5:
        dif_s = int(abs(pace30 - pace_ant))
        if pace30 < pace_ant:
            avisos.append({'nivel': 'ok', 'texto': f"Pace médio melhorou {dif_s} s/km em relação ao mês anterior."})
        else:
            avisos.append({'nivel': 'aviso', 'texto': f"Pace médio piorou {dif_s} s/km em relação ao mês anterior."})
    ultima = max(c['_dia'] for c in validas)
    if (hoje - ultima).days >= 10:
        avisos.append({'nivel': 'aviso', 'texto': f"Sem correr há {(hoje - ultima).days} dias."})
    if pses and sum(pses) / len(pses) >= 8:
        avisos.append({'nivel': 'aviso', 'texto': "Esforço médio alto (8+): as corridas leves podem estar fortes demais."})

    efi = eficiencia(validas, hoje)
    if efi and efi['variacao_pct'] is not None:
        if efi['variacao_pct'] <= -6:
            avisos.append({'nivel': 'alerta', 'texto': f"Eficiência nas corridas leves caiu {abs(efi['variacao_pct'])}%: o mesmo ritmo está pedindo mais batimento. Pode ser cansaço, sono ruim, calor ou começo de doença; considere aliviar."})
        elif efi['variacao_pct'] >= 4:
            avisos.append({'nivel': 'ok', 'texto': f"Eficiência nas corridas leves subiu {efi['variacao_pct']}%: mesmo ritmo com menos batimento, o condicionamento está melhorando."})

    # Aderência: sessões da planilha que já passaram e tiveram corrida no mesmo dia
    aderencia = None
    if versao:
        passadas = [s for s in sessoes_com_data(versao) if s['tipo'] != 'descanso' and hoje - timedelta(days=28) < date.fromisoformat(s['data']) <= hoje]
        if passadas:
            dias_correu = {c['_dia'].isoformat() for c in validas}
            feitas = sum(1 for s in passadas if s['data'] in dias_correu)
            aderencia = {'feitas': feitas, 'planejadas': len(passadas), 'pct': round(feitas / len(passadas) * 100)}
            if aderencia['pct'] < 60:
                avisos.append({'nivel': 'aviso', 'texto': f"Fez {feitas} de {len(passadas)} sessões planejadas nas últimas 4 semanas."})

    return {'semanas': semanas, 'km_4sem': round(km28, 1), 'km_4sem_anteriores': round(km_ant, 1),
            'media_semanal': round(km28 / 4, 1), 'longao_4sem': round(longao, 1),
            'pace_30d': _fmt_pace(pace30), 'pace_30d_anterior': _fmt_pace(pace_ant),
            'fc_media_30d': round(sum(fcs) / len(fcs)) if fcs else None, 'pse_medio_30d': round(sum(pses) / len(pses), 1) if pses else None,
            'previsoes': previsoes, 'base_previsao': base, 'ritmos': ritmos, 'aderencia': aderencia, 'eficiencia': efi, 'avisos': avisos}


def _aluno_token(conn, token):
    if not isinstance(token, str) or not token: return None
    return conn.execute("SELECT id FROM alunos WHERE token_compartilhamento = ?", (token,)).fetchone()


# ---------------------------------------------------------------- profissional
@corrida_bp.route('/api/corrida/<int:aluno_id>')
def carregar(aluno_id):
    conn = get_db()
    try:
        if not pode_aluno(conn, aluno_id, 'treino'):
            return jsonify({"erro": "Aluno não encontrado."}), 404
        hist = historico(conn, aluno_id)
        corridas = corridas_do_aluno(conn, aluno_id)
        vigente = planilha_vigente(hist)
        return jsonify({"historico": hist, "corridas": corridas, "semanas": resumo_semanas(vigente, corridas),
                        "analise": analise(corridas, vigente), "tipos": TIPOS})
    finally:
        conn.close()


@corrida_bp.route('/api/corrida/salvar', methods=['POST'])
def salvar():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        if not pode_aluno(conn, data.get('aluno_id'), 'treino'):
            return jsonify({"erro": "Aluno não encontrado."}), 404
        if not isinstance(data.get('conteudo'), dict):
            return jsonify({"erro": "Planilha inválida."}), 400
        versao = limpar_versao(data['conteudo'])
        if not any(s['sessoes'] for s in versao['semanas']):
            return jsonify({"erro": "Adicione pelo menos uma sessão na planilha."}), 400
        aluno_id = int(data['aluno_id'])
        hist = historico(conn, aluno_id) + [versao]
        conn.execute("""INSERT INTO corrida_planilhas (aluno_id, conteudo_json, atualizado_em) VALUES (?, ?, ?)
                        ON CONFLICT(aluno_id) DO UPDATE SET conteudo_json = excluded.conteudo_json, atualizado_em = excluded.atualizado_em""",
                     (aluno_id, json.dumps(hist[-30:], ensure_ascii=False), datetime.now().isoformat(timespec='seconds')))
        conn.commit()
        return jsonify({"status": "sucesso", "versao": versao})
    finally:
        conn.close()


# ---------------------------------------------------------------- aluno
@corrida_bp.route('/api/public/corrida/<token>')
def dados_aluno(token):
    conn = get_db()
    try:
        a = _aluno_token(conn, token)
        if not a:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        versao = planilha_vigente(historico(conn, a['id']))
        corridas = corridas_do_aluno(conn, a['id'], 200)
        an = analise(corridas, versao)
        # para o aluno: previsões e ritmos (os alertas de volume ficam para o treinador)
        resumo = {k: an[k] for k in ('media_semanal', 'longao_4sem', 'pace_30d', 'pace_30d_anterior', 'previsoes', 'base_previsao', 'ritmos', 'eficiencia')} if an else None
        return jsonify({"planilha": {k: versao.get(k) for k in ('inicio', 'objetivo')} if versao else None,
                        "sessoes": sessoes_com_data(versao), "corridas": corridas[:60],
                        "semanas": resumo_semanas(versao, corridas), "tipos": TIPOS, "analise": resumo})
    finally:
        conn.close()


@corrida_bp.route('/api/public/corrida/registrar', methods=['POST'])
def registrar():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        a = _aluno_token(conn, data.get('token'))
        if not a:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        dist, dur = _num(data.get('distancia_km'), 0, 300), _num(data.get('duracao_min'), 0, 1440)
        if not dist and not dur:
            return jsonify({"erro": "Preencha a distância ou o tempo."}), 400
        dia = _data(data.get('data')) or date.today().isoformat()
        if dia > date.today().isoformat():
            return jsonify({"erro": "A data não pode ser no futuro."}), 400
        fc = _num(data.get('fc_media'), 0, 240)
        pse = _num(data.get('pse'), 0, 10)
        agora = datetime.now()
        hora = agora.strftime('%H:%M') if dia == agora.date().isoformat() else '00:00'
        cur = conn.execute("""INSERT INTO corridas (aluno_id, data, distancia_km, duracao_min, fc_media, pse, obs, fonte, criado_em)
                              VALUES (?, ?, ?, ?, ?, ?, ?, 'manual', ?)""",
                           (a['id'], f"{dia} {hora}", dist, dur, int(fc) if fc else None, int(pse) if pse else None,
                            str(data.get('obs') or '').strip()[:500] or None, agora.isoformat(timespec='seconds')))
        conn.commit()
        return jsonify({"status": "sucesso", "id": cur.lastrowid})
    finally:
        conn.close()


def gravar_corridas(conn, aluno_id, lista):
    """Grava corridas lidas do relógio (Health Connect). As já importadas (mesmo externo_id) são ignoradas. Devolve quantas são novas."""
    novas = 0
    agora = datetime.now().isoformat(timespec='seconds')
    for c in (lista or [])[:200]:
        c = c or {}
        ext = str(c.get('id') or '').strip()[:120]
        try: inicio = datetime.fromisoformat(str(c.get('inicio') or ''))
        except ValueError: continue
        dist = _num(c.get('distancia_km'), 0, 300)
        dur = _num(c.get('duracao_min'), 0, 1440)
        if not ext or not (dist or dur): continue
        fc = _num(c.get('fc_media'), 0, 240)
        cur = conn.execute("""INSERT OR IGNORE INTO corridas (aluno_id, data, distancia_km, duracao_min, fc_media, fonte, origem, externo_id, criado_em)
                              VALUES (?, ?, ?, ?, ?, 'relogio', ?, ?, ?)""",
                           (aluno_id, inicio.strftime('%Y-%m-%d %H:%M'), round(dist, 2) if dist else None, round(dur, 1) if dur else None,
                            int(fc) if fc else None, str(c.get('origem') or '').strip()[:80] or None, ext, agora))
        novas += cur.rowcount
    return novas


@corrida_bp.route('/api/public/corrida/importar', methods=['POST'])
def importar():
    """Corridas lidas do Health Connect pelo app Android. Já importadas são ignoradas."""
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        a = _aluno_token(conn, data.get('token'))
        if not a:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        novas = gravar_corridas(conn, a['id'], data.get('corridas'))
        conn.commit()
        return jsonify({"status": "sucesso", "novas": novas})
    finally:
        conn.close()


@corrida_bp.route('/api/public/corrida/apagar', methods=['POST'])
def apagar():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        a = _aluno_token(conn, data.get('token'))
        if not a:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        # Importadas do relógio voltariam na próxima importação; só as manuais podem ser apagadas
        cur = conn.execute("DELETE FROM corridas WHERE id = ? AND aluno_id = ? AND fonte = 'manual'", (data.get('id'), a['id']))
        conn.commit()
        return jsonify({"status": "sucesso" if cur.rowcount else "ignorado"})
    finally:
        conn.close()
