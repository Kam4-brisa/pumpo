"""Ferramentas do dia a dia do treinador.

- Esforço (PSE 1-10) e dor relatados pelo aluno ao terminar o treino
- Sugestão de aumento de carga (a partir da faixa de repetições da ficha e do que o aluno fez)
- Biblioteca de vídeos de execução da conta
- Ficha com início e fim (periodização): o app do aluno troca de ficha sozinho na data
- "Precisa de atenção": alunos parados, dor relatada, ficha vencida, feedback sem ler, sugestões de carga
- Agenda de aulas presenciais (avulsas ou semanais), com presença e falta
"""
import json
import re
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from flask import Blueprint, jsonify, request, session

from db import get_db
from rotas.acesso import contexto, filtro_alunos, pode_aluno

personal_bp = Blueprint('personal', __name__)


def init_tabelas(conn):
    for tabela, col in (('treinos_concluidos', 'pse INTEGER'), ('treinos_concluidos', 'dor INTEGER DEFAULT 0'),
                        ('treinos_concluidos', 'dor_local TEXT'), ('treinos_concluidos', 'obs TEXT'), ('treinos_concluidos', 'editado_em TEXT'),
                        ('treino_series', "tipo TEXT DEFAULT 'forca'"), ('treino_series', 'duracao REAL'),
                        ('treino_series', 'distancia REAL'), ('treino_series', 'fc INTEGER')):
        try: conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {col}")
        except Exception: pass
    conn.execute("""CREATE TABLE IF NOT EXISTS exercicios_midia (
        org_id INTEGER NOT NULL, chave TEXT NOT NULL, nome TEXT NOT NULL, video TEXT NOT NULL, atualizado_em TEXT,
        PRIMARY KEY (org_id, chave))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS agenda_aulas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, org_id INTEGER NOT NULL, profissional_id INTEGER NOT NULL, aluno_id INTEGER NOT NULL,
        data TEXT NOT NULL, hora TEXT NOT NULL, duracao INTEGER DEFAULT 60, status TEXT DEFAULT 'agendada',
        serie_id TEXT, obs TEXT, criado_em TEXT)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_agenda_org_data ON agenda_aulas(org_id, data)")


# ---------------------------------------------------------------- helpers
def hoje():
    return date.today().isoformat()


def ficha_vigente(historico, dia=None):
    """Versão da ficha que vale no dia: a mais recente cujo início já chegou.
    Versões antigas (sem 'inicio') valem desde sempre."""
    dia = dia or hoje()
    if isinstance(historico, dict):
        return historico
    validas = [v for v in (historico or []) if isinstance(v, dict) and (v.get('inicio') or '') <= dia]
    return validas[-1] if validas else {}


def _chave(nome):
    return re.sub(r'\s+', ' ', (nome or '').strip().lower())


def video_valido(url):
    """Só links https (YouTube, Instagram, Vimeo, Drive etc.). Nada de javascript: ou http."""
    url = (url or '').strip()
    if not url or len(url) > 500:
        return ''
    p = urlparse(url)
    return url if p.scheme == 'https' and p.netloc else ''


def faixa_reps(texto):
    """'8-12' -> (8, 12); '10' -> (10, 10); 'falha' -> None."""
    nums = [int(n) for n in re.findall(r'\d+', str(texto or ''))][:2]
    if not nums or max(nums) > 100:
        return None
    return (min(nums), max(nums))


def incremento(carga):
    if carga < 20:
        return 1.0
    return max(2.5, round(carga * 0.05 / 2.5) * 2.5)


TRAVOU_APOS = 3      # treinos seguidos sem melhorar na mesma carga até sugerir reduzir
FATOR_REDUCAO = 0.9  # reduz ~10% e reconstrói


def carga_reduzida(carga):
    """~10% a menos, numa carga que dá para montar (múltiplo do incremento)."""
    passo = 1.0 if carga < 20 else 2.5
    nova = round(carga * FATOR_REDUCAO / passo) * passo
    if nova >= carga:
        nova = carga - passo
    return max(passo, round(nova, 1))


def _sessoes_exercicio(conn, aluno_id, nome, desde, n_series):
    """Treinos do exercício, do mais antigo ao mais novo, lidos com honestidade:
    só as séries que a ficha pede contam, e treino com menos séries do que o pedido não bate a meta."""
    linhas = conn.execute("""SELECT s.concluido_id, s.carga, s.reps, COALESCE(t.pse, 0) AS pse, COALESCE(t.dor, 0) AS dor
                             FROM treino_series s LEFT JOIN treinos_concluidos t ON t.id = s.concluido_id
                             WHERE s.aluno_id = ? AND s.exercicio = ? AND COALESCE(s.tipo, 'forca') = 'forca' AND COALESCE(s.data, '') >= ?
                             ORDER BY s.concluido_id, s.serie""", (aluno_id, nome, desde)).fetchall()
    por_treino = {}
    for r in linhas:
        por_treino.setdefault(r['concluido_id'], []).append(r)
    sessoes = []
    for series in por_treino.values():
        feitas = [s for s in series if (s['reps'] or 0) > 0][:n_series] if n_series else [s for s in series if (s['reps'] or 0) > 0]
        if not feitas:
            continue
        sessoes.append({"carga": max(s['carga'] or 0 for s in feitas), "min_reps": min(s['reps'] for s in feitas),
                        "completo": len(feitas) >= (n_series or 1), "pse": series[0]['pse'], "dor": series[0]['dor']})
    return sessoes


def _travou(sessoes, topo):
    """Treinos seguidos, do mais novo para trás, na mesma carga, sem bater o topo e sem melhorar
    as repetições em relação aos treinos anteriores com essa carga (melhorar 1 rep já é progresso)."""
    n = 0
    for i in range(len(sessoes) - 1, -1, -1):
        s = sessoes[i]
        if s['completo'] and s['min_reps'] >= topo:
            break
        if i < len(sessoes) - 1 and s['carga'] != sessoes[i + 1]['carga']:
            break
        antes = []
        for j in range(i - 1, -1, -1):
            if sessoes[j]['carga'] != s['carga']:
                break
            antes.append(sessoes[j]['min_reps'])
        if antes and s['min_reps'] > max(antes):
            break
        n += 1
    return n


def sugestoes_carga(conn, aluno_id):
    """Sugestões de carga por exercício da ficha vigente (progressão dupla na faixa de repetições):
    - subir: topo da faixa em todas as séries pedidas nos 2 últimos treinos, mesma carga, sem dor e sem esforço máximo;
    - reduzir: 3 treinos seguidos na mesma carga sem melhorar as repetições; ~10% a menos para reconstruir.
    Só contam os treinos desde o início da ficha: com ficha nova, o histórico antigo não decide nada."""
    row = conn.execute("SELECT conteudo_json FROM treinos WHERE aluno_id = ?", (aluno_id,)).fetchone()
    if not row:
        return []
    try:
        vigente = ficha_vigente(json.loads(row['conteudo_json']))
    except (ValueError, TypeError):
        return []
    ficha = vigente.get('ficha') or []
    desde = vigente.get('inicio') or ''
    prescritos = {}
    for bloco in ficha:
        for ex in (bloco or {}).get('exercicios') or []:
            if (ex.get('tipo') or 'forca') != 'forca':
                continue
            faixa = faixa_reps(ex.get('reps'))
            if faixa and ex.get('nome'):
                series = re.findall(r'\d+', str(ex.get('series') or ''))
                prescritos[ex['nome'].strip()] = (faixa, min(int(series[0]), 20) if series else 0)

    sugestoes = []
    for nome, ((base, topo), n_series) in prescritos.items():
        sessoes = _sessoes_exercicio(conn, aluno_id, nome, desde, n_series)
        if len(sessoes) < 2:
            continue
        a, b = sessoes[-1], sessoes[-2]
        if a['carga'] <= 0:
            continue
        bateu = lambda s: s['completo'] and s['min_reps'] >= topo
        if a['carga'] == b['carga'] and bateu(a) and bateu(b) and not a['dor'] and a['pse'] < 9:
            sugestoes.append({"exercicio": nome, "tipo": "subir", "carga_atual": a['carga'],
                              "sugerida": a['carga'] + incremento(a['carga']),
                              "motivo": f"Fez {topo}+ repetições em todas as séries nos 2 últimos treinos. Volta para {base} repetições."})
            continue
        travou = _travou(sessoes, topo)
        if travou >= TRAVOU_APOS:
            sugestoes.append({"exercicio": nome, "tipo": "reduzir", "carga_atual": a['carga'],
                              "sugerida": carga_reduzida(a['carga']),
                              "motivo": f"Sem melhorar as repetições há {travou} treinos com {a['carga']:g} kg. Reduzir ~10% e reconstruir."})
    return sugestoes


# ---------------------------------------------------------------- aluno: esforço e dor
@personal_bp.route('/api/public/treino/feedback', methods=['POST'])
def feedback_treino():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        aluno = conn.execute("SELECT id FROM alunos WHERE token_compartilhamento = ?", (data.get('token'),)).fetchone()
        if not aluno:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        try:
            pse = int(data.get('pse'))
        except (TypeError, ValueError):
            pse = None
        if pse is not None and not 1 <= pse <= 10:
            pse = None
        dor = 1 if data.get('dor') else 0
        cur = conn.execute("""UPDATE treinos_concluidos SET pse = ?, dor = ?, dor_local = ?, obs = ?
                              WHERE id = ? AND aluno_id = ?""",
                           (pse, dor, str(data.get('dor_local') or '')[:120] if dor else None,
                            str(data.get('obs') or '')[:500] or None, data.get('id'), aluno['id']))
        conn.commit()
        return jsonify({"status": "sucesso" if cur.rowcount else "ignorado"})
    finally:
        conn.close()


# ---------------------------------------------------------------- biblioteca de vídeos
def salvar_videos_da_ficha(conn, org_id, ficha):
    agora = datetime.now().isoformat(timespec='seconds')
    for bloco in ficha or []:
        for ex in (bloco or {}).get('exercicios') or []:
            url = video_valido(ex.get('video'))
            if url and ex.get('nome'):
                conn.execute("""INSERT INTO exercicios_midia (org_id, chave, nome, video, atualizado_em) VALUES (?, ?, ?, ?, ?)
                                ON CONFLICT(org_id, chave) DO UPDATE SET video = excluded.video, nome = excluded.nome,
                                atualizado_em = excluded.atualizado_em""",
                             (org_id, _chave(ex['nome']), ex['nome'].strip()[:120], url, agora))


@personal_bp.route('/api/org/exercicios_midia')
def listar_videos():
    conn = get_db()
    ctx = contexto(conn)
    if not ctx:
        conn.close()
        return jsonify({}), 403
    rows = conn.execute("SELECT nome, video FROM exercicios_midia WHERE org_id = ? ORDER BY nome", (ctx['org_id'],)).fetchall()
    conn.close()
    return jsonify({_chave(r['nome']): {"nome": r['nome'], "video": r['video']} for r in rows})


# ---------------------------------------------------------------- precisa de atenção
@personal_bp.route('/api/org/atencao')
def precisa_atencao():
    conn = get_db()
    ctx = contexto(conn)
    if not ctx:
        conn.close()
        return jsonify({}), 403
    try:
        dias = min(max(int(request.args.get('dias', 7)), 2), 60)
    except ValueError:
        dias = 7
    sql, params = filtro_alunos(ctx)
    alunos = conn.execute(f"SELECT a.id, a.nome FROM alunos a WHERE {sql}", params).fetchall()
    corte = (date.today() - timedelta(days=dias)).isoformat()
    corte_dor = (date.today() - timedelta(days=14)).isoformat()
    ve_treino = ctx['funcao'] in ('completo', 'treino')
    from rotas.analise import cargas_corrida, pmc
    from rotas.saude import cargas_relogio, queda_passos
    from rotas.corrida import analise as analise_corrida, corridas_do_aluno, historico as hist_corrida, planilha_vigente
    itens = {"parados": [], "dor": [], "ficha": [], "carga": [], "fadiga": [], "corrida": [], "passos": [], "feedbacks": 0}
    c120 = (date.today() - timedelta(days=120)).isoformat()
    for a in alunos:
        # treino, corrida ou exercício do relógio contam como atividade
        ultimo = conn.execute("""SELECT MAX(u) FROM (SELECT MAX(data) AS u FROM treinos_concluidos WHERE aluno_id = ?
                                 UNION ALL SELECT MAX(data) FROM corridas WHERE aluno_id = ?
                                 UNION ALL SELECT MAX(inicio) FROM saude_exercicios WHERE aluno_id = ?)""", (a['id'], a['id'], a['id'])).fetchone()[0]
        queda = queda_passos(conn, a['id'])
        if queda:
            itens['passos'].append({"id": a['id'], "nome": a['nome'], **queda})
        if not ultimo or ultimo[:10] < corte:
            itens['parados'].append({"id": a['id'], "nome": a['nome'], "ultimo": ultimo[:10] if ultimo else None})
        d = conn.execute("""SELECT data, dor_local, pse FROM treinos_concluidos WHERE aluno_id = ? AND dor = 1 AND data >= ?
                            ORDER BY id DESC LIMIT 1""", (a['id'], corte_dor)).fetchone()
        if d:
            itens['dor'].append({"id": a['id'], "nome": a['nome'], "data": d['data'][:10], "local": d['dor_local'] or 'não informado'})
        if ve_treino:
            row = conn.execute("SELECT conteudo_json FROM treinos WHERE aluno_id = ?", (a['id'],)).fetchone()
            hist = []
            if row:
                try: hist = json.loads(row['conteudo_json'])
                except (ValueError, TypeError): hist = []
            vig = ficha_vigente(hist)
            if not vig.get('ficha'):
                itens['ficha'].append({"id": a['id'], "nome": a['nome'], "motivo": "sem ficha de treino"})
            elif vig.get('fim') and vig['fim'] < hoje():
                itens['ficha'].append({"id": a['id'], "nome": a['nome'], "motivo": f"ficha venceu em {vig['fim'][8:10]}/{vig['fim'][5:7]}"})
            for s in sugestoes_carga(conn, a['id']):
                itens['carga'].append({"id": a['id'], "nome": a['nome'], **s})
            sess = [{'dia': r['dia'], 'carga': (r['duracao'] or 50) * (r['pse'] or 6)} for r in conn.execute(
                """SELECT substr(data, 1, 10) AS dia, duracao, pse FROM treinos_concluidos
                   WHERE aluno_id = ? AND data >= ? AND COALESCE(status, '') != 'Descansou'""", (a['id'], c120))] + cargas_corrida(conn, a['id'], c120) + cargas_relogio(conn, a['id'], c120)
            p = pmc(sess, date.today()) if sess else None
            if p and p['status'] and p['status']['nivel'] == 'down' and p['atual']['condicionamento'] >= 1:
                itens['fadiga'].append({"id": a['id'], "nome": a['nome'], "forma": p['atual']['forma']})
            corridas = corridas_do_aluno(conn, a['id'], 60)
            if corridas:
                an = analise_corrida(corridas, planilha_vigente(hist_corrida(conn, a['id'])))
                for aviso in (an or {}).get('avisos', []):
                    if aviso['nivel'] == 'alerta':
                        itens['corrida'].append({"id": a['id'], "nome": a['nome'], "texto": aviso['texto']})
    # ficha de saúde: PAR-Q com "Sim" sem liberação médica e fichas que os alunos acabaram de preencher
    from rotas.acesso import pode_area
    if pode_area(ctx, 'clinico'):
        corte7 = (date.today() - timedelta(days=7)).isoformat()
        itens['parq'], itens['fichas_novas'] = [], []
        for r in conn.execute(f"SELECT a.id, a.nome, a.anamnese FROM alunos a WHERE {sql} AND a.anamnese LIKE '%preenchida_pelo_aluno%'", params):
            try: ana = json.loads(r['anamnese'])
            except (TypeError, ValueError): continue
            if ana.get('parq_positivo') and not ana.get('liberacao_medica'):
                itens['parq'].append({"id": r['id'], "nome": r['nome']})
            if (ana.get('preenchida_pelo_aluno') or '') >= corte7:
                itens['fichas_novas'].append({"id": r['id'], "nome": r['nome'], "data": ana['preenchida_pelo_aluno'][:10]})
    if ctx.get('dono'):
        from rotas.mensalidades import situacao_mes
        lista, _ = situacao_mes(conn, ctx['org_id'], date.today().strftime('%Y-%m'))
        itens['mensalidades'] = [{"id": x['id'], "nome": x['nome'], "dias": x['dias'], "valor": x['plano']['valor']}
                                 for x in lista if x['status'] == 'atrasado']
    itens['feedbacks'] = conn.execute(f"""SELECT COUNT(*) FROM checkins c JOIN alunos a ON a.id = c.aluno_id
                                          WHERE {sql} AND c.status_leitura = 0""", params).fetchone()[0]
    conn.close()
    itens['parados'].sort(key=lambda x: x['ultimo'] or '')
    itens['dias'] = dias
    return jsonify(itens)


@personal_bp.route('/api/org/sugestoes_carga/<int:aluno_id>')
def sugestoes_aluno(aluno_id):
    conn = get_db()
    if not pode_aluno(conn, aluno_id, 'treino'):
        conn.close()
        return jsonify({"erro": "Aluno não encontrado."}), 404
    s = sugestoes_carga(conn, aluno_id)
    conn.close()
    return jsonify(s)


# ---------------------------------------------------------------- agenda
STATUS_AULA = {'agendada', 'feita', 'falta', 'cancelada'}


def _data_ok(v):
    try: return datetime.strptime(str(v), '%Y-%m-%d').date()
    except ValueError: return None


def _hora_ok(v):
    return str(v) if re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', str(v or '')) else None


def _aula_visivel(conn, ctx, aula_id):
    sql, params = filtro_alunos(ctx)
    return conn.execute(f"""SELECT g.* FROM agenda_aulas g JOIN alunos a ON a.id = g.aluno_id
                            WHERE g.id = ? AND g.org_id = ? AND {sql}""", [aula_id, ctx['org_id']] + params).fetchone()


@personal_bp.route('/api/agenda', methods=['GET', 'POST'])
def agenda():
    conn = get_db()
    ctx = contexto(conn)
    if not ctx:
        conn.close()
        return jsonify({"erro": "Negado"}), 403
    try:
        if request.method == 'GET':
            inicio = _data_ok(request.args.get('inicio')) or date.today()
            fim = inicio + timedelta(days=min(max(int(request.args.get('dias', 7) or 7), 1), 42))
            sql, params = filtro_alunos(ctx)
            filtro_prof = ""
            if request.args.get('meus') == '1':
                filtro_prof, params = " AND g.profissional_id = ?", params + [ctx['uid']]
            aulas = conn.execute(f"""SELECT g.id, g.aluno_id, a.nome AS aluno, g.profissional_id, COALESCE(u.nome_completo, u.username) AS profissional,
                                            g.data, g.hora, g.duracao, g.status, g.serie_id, g.obs
                                     FROM agenda_aulas g JOIN alunos a ON a.id = g.aluno_id LEFT JOIN usuarios u ON u.id = g.profissional_id
                                     WHERE g.org_id = ? AND g.data >= ? AND g.data < ? AND {sql}{filtro_prof}
                                     ORDER BY g.data, g.hora""", [ctx['org_id'], inicio.isoformat(), fim.isoformat()] + params).fetchall()
            return jsonify([dict(x) for x in aulas])

        data = request.get_json(silent=True) or {}
        if not pode_aluno(conn, data.get('aluno_id'), ctx=ctx):
            return jsonify({"erro": "Aluno não encontrado."}), 404
        dia, hora = _data_ok(data.get('data')), _hora_ok(data.get('hora'))
        if not dia or not hora:
            return jsonify({"erro": "Informe data e horário."}), 400
        prof = ctx['uid']
        if data.get('profissional_id') and (ctx['dono'] or ctx['funcao'] == 'recepcao'):
            pid = int(data['profissional_id']) if str(data['profissional_id']).isdigit() else 0
            ok = pid == ctx['org_id'] or conn.execute("SELECT 1 FROM usuarios WHERE id = ? AND owner_id = ? AND role = 'funcionario'",
                                                       (pid, ctx['org_id'])).fetchone()
            if not ok:
                return jsonify({"erro": "Profissional inválido."}), 400
            prof = pid
        try:
            duracao = min(max(int(data.get('duracao') or 60), 10), 240)
            semanas = min(max(int(data.get('repetir_semanas') or 0), 0), 26)
        except (TypeError, ValueError):
            return jsonify({"erro": "Dados inválidos."}), 400
        serie = f"s{datetime.now().timestamp():.0f}{ctx['uid']}" if semanas else None
        agora = datetime.now().isoformat(timespec='seconds')
        conn.executemany("""INSERT INTO agenda_aulas (org_id, profissional_id, aluno_id, data, hora, duracao, serie_id, obs, criado_em)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                         [(ctx['org_id'], prof, int(data['aluno_id']), (dia + timedelta(weeks=i)).isoformat(), hora, duracao, serie,
                           str(data.get('obs') or '')[:200] or None, agora) for i in range(semanas + 1)])
        conn.commit()
        return jsonify({"status": "sucesso", "criadas": semanas + 1})
    finally:
        conn.close()


@personal_bp.route('/api/agenda/<int:aula_id>', methods=['PUT', 'DELETE'])
def agenda_item(aula_id):
    conn = get_db()
    ctx = contexto(conn)
    try:
        aula = _aula_visivel(conn, ctx, aula_id) if ctx else None
        if not aula:
            return jsonify({"erro": "Aula não encontrada."}), 404
        if request.method == 'DELETE':
            if request.args.get('serie') == '1' and aula['serie_id']:
                conn.execute("DELETE FROM agenda_aulas WHERE org_id = ? AND serie_id = ? AND data >= ?", (ctx['org_id'], aula['serie_id'], aula['data']))
            else:
                conn.execute("DELETE FROM agenda_aulas WHERE id = ?", (aula_id,))
            conn.commit()
            return jsonify({"status": "sucesso"})
        data = request.get_json(silent=True) or {}
        campos, valores = [], []
        if 'status' in data:
            if data['status'] not in STATUS_AULA:
                return jsonify({"erro": "Status inválido."}), 400
            campos.append('status = ?'); valores.append(data['status'])
        if 'data' in data or 'hora' in data:  # reagendar
            dia, hora = _data_ok(data.get('data', aula['data'])), _hora_ok(data.get('hora', aula['hora']))
            if not dia or not hora:
                return jsonify({"erro": "Data ou horário inválido."}), 400
            campos += ['data = ?', 'hora = ?', "status = 'agendada'"]; valores += [dia.isoformat(), hora]
        if 'obs' in data:
            campos.append('obs = ?'); valores.append(str(data['obs'] or '')[:200] or None)
        if campos:
            conn.execute(f"UPDATE agenda_aulas SET {', '.join(campos)} WHERE id = ?", valores + [aula_id])
            conn.commit()
        return jsonify({"status": "sucesso"})
    finally:
        conn.close()


def proximas_aulas(conn, aluno_id, limite=3):
    agora = datetime.now()
    rows = conn.execute("""SELECT data, hora, duracao FROM agenda_aulas WHERE aluno_id = ? AND status = 'agendada'
                           AND (data > ? OR (data = ? AND hora >= ?)) ORDER BY data, hora LIMIT ?""",
                        (aluno_id, agora.date().isoformat(), agora.date().isoformat(), agora.strftime('%H:%M'), limite)).fetchall()
    return [dict(r) for r in rows]
