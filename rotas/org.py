from flask import Blueprint, request, jsonify, session
from werkzeug.security import generate_password_hash
import json
import os
import re
import uuid
from datetime import datetime, timedelta
from db import get_db, plano_efetivo
from rotas.ia import LIMITE_ALUNOS_FREE
from uploads import salvar_imagem, ImagemInvalida
from rotas.acesso import FUNCOES, contexto, filtro_alunos, pode_aluno, pode_area
from rotas.personal import salvar_videos_da_ficha, video_valido

org_bp = Blueprint('org', __name__)

def org_da_sessao():
    """Id da conta dona dos alunos: o próprio profissional, ou o dono da equipe no caso de funcionário."""
    return session['user_id'] if session.get('role') in ['organizacao', 'comum'] else session.get('owner_id')

def aluno_e_da_org(conn, aluno_id, area=None):
    """Só deixa mexer em alunos que a pessoa enxerga, e só na área que a função dela permite.
    area: None (dados básicos), 'dieta', 'treino' ou 'clinico' (anamnese e avaliação). Ver rotas/acesso.py."""
    return pode_aluno(conn, aluno_id, area)

NAO_ENCONTRADO = ({"erro": "Aluno não encontrado."}, 404)

# ==========================================
# DIETAS, TREINOS E MODELOS
# ==========================================
@org_bp.route('/api/dieta/salvar', methods=['POST'])
def salvar_dieta():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    try:
        data = request.json
        aluno_id, nova_versao = int(data.get('aluno_id')), data.get('conteudo')
        conn = get_db()
        if not aluno_e_da_org(conn, data.get('aluno_id'), 'dieta'):
            conn.close()
            return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
        existe = conn.execute("SELECT conteudo_json FROM dietas WHERE aluno_id = ?", (aluno_id,)).fetchone()
        if existe:
            historico = json.loads(existe['conteudo_json']) if existe['conteudo_json'] else []
            if not isinstance(historico, list): historico = [historico]
            historico.append(nova_versao)
            conn.execute("UPDATE dietas SET conteudo_json = ?, data_atualizacao = ? WHERE aluno_id = ?", (json.dumps(historico), datetime.now().strftime('%Y-%m-%d %H:%M:%S'), aluno_id))
        else:
            conn.execute("INSERT INTO dietas (aluno_id, conteudo_json) VALUES (?, ?)", (aluno_id, json.dumps([nova_versao])))
        conn.commit()
        conn.close()
        return jsonify({"status": "sucesso"})
    except Exception as e: return jsonify({"erro": str(e)}), 500

@org_bp.route('/api/dieta/carregar/<int:aluno_id>', methods=['GET'])
def carregar_dieta(aluno_id):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    conn = get_db()
    if not aluno_e_da_org(conn, aluno_id, 'dieta'):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    dieta = conn.execute("SELECT conteudo_json FROM dietas WHERE aluno_id = ?", (aluno_id,)).fetchone()
    conn.close()
    if dieta: return jsonify({"historico": json.loads(dieta['conteudo_json'])})
    return jsonify({"historico": []})

def normalizar_exercicios(exercicios):
    """Campos que o app do aluno interpreta: tipo, bi-set (junto = feito em sequência com o próximo) e drop-set (quedas de carga)."""
    if not isinstance(exercicios, list):
        return
    for ex in exercicios:
        if not isinstance(ex, dict):
            continue
        ex['video'] = video_valido(ex.get('video'))
        ex['tipo'] = ex.get('tipo') if ex.get('tipo') in ('forca', 'tempo', 'cardio') else 'forca'
        ex['junto'] = ex.get('junto') is True and ex['tipo'] != 'cardio'
        try:
            drop = int(ex.get('drop') or 0)
        except (TypeError, ValueError):
            drop = 0
        ex['drop'] = max(0, min(3, drop)) if ex['tipo'] == 'forca' else 0
    # o último não tem com quem se juntar
    validos = [e for e in exercicios if isinstance(e, dict)]
    if validos:
        validos[-1]['junto'] = False
    for atual, prox in zip(validos, validos[1:]):
        if prox['tipo'] == 'cardio':
            atual['junto'] = False


@org_bp.route('/api/treino/salvar', methods=['POST'])
def salvar_treino():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    try:
        data = request.json
        aluno_id, nova_versao = int(data.get('aluno_id')), data.get('conteudo')
        conn = get_db()
        if not aluno_e_da_org(conn, data.get('aluno_id'), 'treino'):
            conn.close()
            return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
        if isinstance(nova_versao, dict):
            for campo in ('inicio', 'fim'):
                v = str(nova_versao.get(campo) or '')
                nova_versao[campo] = v if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v) else None
            for bloco in nova_versao.get('ficha') or []:
                normalizar_exercicios((bloco or {}).get('exercicios'))
            salvar_videos_da_ficha(conn, org_da_sessao(), nova_versao.get('ficha'))
        existe = conn.execute("SELECT conteudo_json FROM treinos WHERE aluno_id = ?", (aluno_id,)).fetchone()
        if existe:
            historico = json.loads(existe['conteudo_json']) if existe['conteudo_json'] else []
            if not isinstance(historico, list): historico = [historico]
            historico.append(nova_versao)
            conn.execute("UPDATE treinos SET conteudo_json = ?, data_atualizacao = ? WHERE aluno_id = ?", (json.dumps(historico), datetime.now().strftime('%Y-%m-%d %H:%M:%S'), aluno_id))
        else:
            conn.execute("INSERT INTO treinos (aluno_id, conteudo_json) VALUES (?, ?)", (aluno_id, json.dumps([nova_versao])))
        conn.commit()
        conn.close()
        return jsonify({"status": "sucesso"})
    except Exception as e: return jsonify({"erro": str(e)}), 500

@org_bp.route('/api/treino/carregar/<int:aluno_id>', methods=['GET'])
def carregar_treino(aluno_id):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    conn = get_db()
    if not aluno_e_da_org(conn, aluno_id, 'treino'):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    treino = conn.execute("SELECT conteudo_json FROM treinos WHERE aluno_id = ?", (aluno_id,)).fetchone()
    conn.close()
    if treino: return jsonify({"historico": json.loads(treino['conteudo_json'])})
    return jsonify({"historico": []})

@org_bp.route('/api/modelos/salvar', methods=['POST'])
def salvar_modelo():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    org_id = session['user_id'] if session['role'] in ['organizacao', 'comum'] else session.get('owner_id')
    data = request.json
    conn = get_db()
    conn.execute("INSERT INTO modelos (owner_id, tipo, nome, conteudo_json) VALUES (?, ?, ?, ?)", (org_id, data['tipo'], data['nome'], json.dumps(data['conteudo'])))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@org_bp.route('/api/modelos/listar/<tipo>', methods=['GET'])
def listar_modelos(tipo):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify([]), 403
    org_id = session['user_id'] if session['role'] in ['organizacao', 'comum'] else session.get('owner_id')
    conn = get_db()
    modelos = conn.execute("SELECT id, nome, conteudo_json FROM modelos WHERE owner_id = ? AND tipo = ? ORDER BY nome ASC", (org_id, tipo)).fetchall()
    conn.close()
    return jsonify([{"id": m['id'], "nome": m['nome'], "conteudo": json.loads(m['conteudo_json'])} for m in modelos])

@org_bp.route('/api/modelos/deletar/<int:id>', methods=['DELETE'])
def deletar_modelo(id):
    # modelo é da conta inteira: só o dono apaga
    if session.get('role') not in ['organizacao', 'comum']: return jsonify({"erro": "Só o dono da conta pode excluir modelos."}), 403
    org_id = session['user_id'] if session['role'] in ['organizacao', 'comum'] else session.get('owner_id')
    conn = get_db()
    conn.execute("DELETE FROM modelos WHERE id = ? AND owner_id = ?", (id, org_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

# ==========================================
# GERENCIAMENTO DE ALUNOS E EQUIPE
# ==========================================
@org_bp.route('/api/org/delete_aluno/<int:id>', methods=['DELETE'])
def delete_aluno(id):
    if session.get('role') not in ['organizacao', 'comum']: return jsonify({"erro": "Só o dono da conta pode excluir alunos."}), 403
    conn = get_db()
    if not aluno_e_da_org(conn, id):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    conn.execute("DELETE FROM evolucao WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM dietas WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM treinos WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM checkins WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM diario_alimentar WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM treinos_concluidos WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM treino_series WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM aluno_responsaveis WHERE aluno_id = ?", (id,))
    conn.execute("DELETE FROM alunos WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@org_bp.route('/api/org/edit_aluno/<int:id>', methods=['PUT'])
def edit_aluno(id):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    data = request.json
    conn = get_db()
    if not aluno_e_da_org(conn, id):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    conn.execute("UPDATE alunos SET nome = ?, objetivo = ?, peso_inicial = ? WHERE id = ?", (data['nome'], data['objetivo'], data['peso_inicial'], id))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@org_bp.route('/api/org/delete_funcionario/<int:id>', methods=['DELETE'])
def delete_funcionario(id):
    if session.get('role') != 'organizacao': return jsonify({"erro": "Negado"}), 403
    conn = get_db()
    func = conn.execute("SELECT id FROM usuarios WHERE id = ? AND owner_id = ?", (id, session['user_id'])).fetchone()
    if not func: return jsonify({"erro": "Não encontrado"}), 404
    conn.execute("DELETE FROM aluno_responsaveis WHERE usuario_id = ?", (id,))
    conn.execute("DELETE FROM usuarios WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

def _funcao_valida(data):
    f = data.get('funcao')
    return f if f in FUNCOES else 'completo'

@org_bp.route('/api/org/edit_funcionario/<int:id>', methods=['PUT'])
def edit_funcionario(id):
    if session.get('role') != 'organizacao': return jsonify({"erro": "Negado"}), 403
    data = request.json
    conn = get_db()
    func = conn.execute("SELECT id FROM usuarios WHERE id = ? AND owner_id = ?", (id, session['user_id'])).fetchone()
    if not func: return jsonify({"erro": "Não encontrado"}), 404
    try:
        if data.get('senha') and data['senha'].strip() != '':
            conn.execute("UPDATE usuarios SET nome_completo = ?, username = ?, senha = ? WHERE id = ?", (data['nome_completo'], data['username'], generate_password_hash(data['senha']), id))
        else:
            conn.execute("UPDATE usuarios SET nome_completo = ?, username = ? WHERE id = ?", (data['nome_completo'], data['username'], id))
        conn.execute("UPDATE usuarios SET funcao = ?, ve_todos = ? WHERE id = ?", (_funcao_valida(data), 1 if data.get('ve_todos') else 0, id))
        conn.commit()
        return jsonify({"status": "sucesso"})
    except Exception: return jsonify({"erro": "Usuário já existe"}), 400
    finally: conn.close()

@org_bp.route('/api/org/listar_equipe')
def listar_equipe():
    conn = get_db()
    ctx = contexto(conn)
    # dono gerencia; recepção só consulta, para distribuir alunos
    if not ctx or not (session.get('role') == 'organizacao' or ctx['funcao'] == 'recepcao'):
        conn.close()
        return jsonify([]), 403
    equipe = conn.execute("SELECT id, username, nome_completo, status, funcao, ve_todos FROM usuarios WHERE owner_id = ? AND role = 'funcionario'", (ctx['org_id'],)).fetchall()
    org = conn.execute("SELECT limite_licencas FROM usuarios WHERE id = ?", (ctx['org_id'],)).fetchone()
    conn.close()
    return jsonify({"limite": org['limite_licencas'], "usadas": len(equipe), "equipe": [dict(e) for e in equipe],
                    "funcoes": {k: v['nome'] for k, v in FUNCOES.items()}})

@org_bp.route('/api/org/add_funcionario', methods=['POST'])
def add_funcionario():
    if session.get('role') != 'organizacao': return jsonify({"erro": "Negado"}), 403
    data = request.json
    conn = get_db()
    org = conn.execute("SELECT limite_licencas FROM usuarios WHERE id = ?", (session['user_id'],)).fetchone()
    usadas = conn.execute("SELECT COUNT(*) FROM usuarios WHERE owner_id = ? AND role = 'funcionario'", (session['user_id'],)).fetchone()[0]
    if usadas >= org['limite_licencas']:
        conn.close()
        return jsonify({"erro": "Limite de profissionais atingido!"}), 400
    try:
        conn.execute("INSERT INTO usuarios (username, senha, role, nome_completo, owner_id, status, funcao, ve_todos) VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                     (data['username'], generate_password_hash(data['senha']), 'funcionario', data['nome_completo'], session['user_id'],
                      _funcao_valida(data), 1 if data.get('ve_todos') else 0))
        conn.commit()
        return jsonify({"status": "sucesso"})
    except Exception: return jsonify({"erro": "Usuário já existe!"}), 400
    finally: conn.close()

@org_bp.route('/api/org/listar_alunos')
def listar_alunos():
    conn = get_db()
    ctx = contexto(conn)
    if not ctx:
        conn.close()
        return jsonify([]), 403
    sql, params = filtro_alunos(ctx)
    alunos = [dict(a) for a in conn.execute(f"SELECT a.* FROM alunos a WHERE {sql}", params).fetchall()]
    resp = {}
    for r in conn.execute("""SELECT r.aluno_id, u.id, u.nome_completo, u.username FROM aluno_responsaveis r
                             JOIN usuarios u ON u.id = r.usuario_id JOIN alunos a ON a.id = r.aluno_id WHERE a.org_id = ?""", (ctx['org_id'],)):
        resp.setdefault(r['aluno_id'], []).append({"id": r['id'], "nome": r['nome_completo'] or r['username']})
    # resumo do acompanhamento pro card: último treino, treinos da semana e, pra quem vê a parte clínica, a curva de peso
    ids = [a['id'] for a in alunos]
    treinos, pesos = {}, {}
    if ids:
        marcas = ','.join('?' * len(ids))
        semana = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        for r in conn.execute(f"""SELECT aluno_id, MAX(data) ultimo, SUM(CASE WHEN data >= ? THEN 1 ELSE 0 END) semana
                                  FROM treinos_concluidos WHERE aluno_id IN ({marcas}) GROUP BY aluno_id""", [semana, *ids]):
            treinos[r['aluno_id']] = (r['ultimo'], r['semana'])
        if pode_area(ctx, 'clinico'):
            for r in conn.execute(f"SELECT aluno_id, peso FROM evolucao WHERE aluno_id IN ({marcas}) AND peso > 0 ORDER BY data", ids):
                pesos.setdefault(r['aluno_id'], []).append(r['peso'])
    conn.close()
    for a in alunos:
        a['responsaveis'] = resp.get(a['id'], [])
        a.pop('anamnese', None)  # dado de saúde: só sai pela rota da anamnese, que checa a função
        ultimo, semana = treinos.get(a['id'], (None, 0))
        a['ultimo_treino'], a['treinos_semana'] = ultimo, semana or 0
        a['pesos'] = pesos.get(a['id'], [])[-8:]
    return jsonify(alunos)

@org_bp.route('/api/org/add_aluno', methods=['POST'])
def add_aluno():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    data = request.json
    org_id = session['user_id'] if session['role'] in ['organizacao', 'comum'] else session.get('owner_id')
    
    conn = get_db()
    org = conn.execute("SELECT limite_alunos, plano, vencimento FROM usuarios WHERE id = ?", (org_id,)).fetchone()
    qtd_alunos_atual = conn.execute("SELECT COUNT(*) FROM alunos WHERE org_id = ?", (org_id,)).fetchone()[0]
    
    limite = org['limite_alunos'] if org and org['limite_alunos'] else 5 
    if not org or plano_efetivo(org['plano'], org['vencimento']) == 'free': limite = min(limite, LIMITE_ALUNOS_FREE)
    
    if qtd_alunos_atual >= limite:
        conn.close()
        gratis = not org or plano_efetivo(org['plano'], org['vencimento']) == 'free'
        return jsonify({"erro": "Limite de alunos atingido! Faça upgrade do seu plano.", "limite": limite, "gratis": gratis}), 400

    cur = conn.execute("INSERT INTO alunos (nome, objetivo, peso_inicial, created_by, org_id) VALUES (?, ?, ?, ?, ?)",
                       (data['nome'], data['objetivo'], data['peso_inicial'], session['user_id'], org_id))
    ctx = contexto(conn)
    # Membro da equipe (menos recepção) vira responsável pelo aluno que cadastrou
    if ctx and not ctx['dono'] and ctx['funcao'] != 'recepcao':
        conn.execute("INSERT OR IGNORE INTO aluno_responsaveis (aluno_id, usuario_id) VALUES (?, ?)", (cur.lastrowid, ctx['uid']))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@org_bp.route('/api/org/anamnese/<int:aluno_id>', methods=['GET', 'POST'])
def gerenciar_anamnese(aluno_id):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    conn = get_db()
    if not aluno_e_da_org(conn, aluno_id, 'clinico'):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    if request.method == 'POST':
        conn.execute("UPDATE alunos SET anamnese = ? WHERE id = ?", (json.dumps(request.json), aluno_id))
        conn.commit()
        conn.close()
        return jsonify({"status": "sucesso"})
    else:
        row = conn.execute("SELECT anamnese FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
        conn.close()
        return jsonify(json.loads(row['anamnese']) if row and row['anamnese'] else {})

@org_bp.route('/api/org/get_evolucao/<int:aluno_id>')
def get_evolucao(aluno_id):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({}), 403
    conn = get_db()
    if not aluno_e_da_org(conn, aluno_id, 'clinico'):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    aluno = conn.execute("SELECT nome, objetivo, peso_inicial FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    historico = conn.execute("SELECT * FROM evolucao WHERE aluno_id = ? ORDER BY data ASC", (aluno_id,)).fetchall()
    conn.close()
    return jsonify({"aluno": dict(aluno) if aluno else {}, "historico": [dict(h) for h in historico]})

@org_bp.route('/api/org/add_evolucao', methods=['POST'])
def add_evolucao():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    data = request.json
    conn = get_db()
    if not aluno_e_da_org(conn, data.get('aluno_id'), 'clinico'):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    try:
        fotos = [salvar_imagem(data.get(k), 'evolucao') for k in ('foto_frente', 'foto_perfil', 'foto_costas')]
    except ImagemInvalida as e:
        conn.close()
        return jsonify({"erro": str(e)}), 400
    conn.execute("""INSERT INTO evolucao (aluno_id, data, peso, bf, cintura, braco, coxa, foto_frente, foto_perfil, foto_costas)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                 (data['aluno_id'], data['data'], data['peso'], data.get('bf',0), data.get('cintura',0), data.get('braco', 0), data.get('coxa', 0), *fotos))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

# Medidas caseiras (POF 2017-2018/IBGE) em gramas para os alimentos da TACO
_MEDIDAS = None
_ORDEM_MEDIDAS = ['unidade', 'unidade pequena', 'unidade grande', 'fatia', 'filé', 'bife', 'posta', 'pedaço', 'rodela', 'colher de sopa',
                  'colher de sobremesa', 'colher de chá', 'colher de café', 'colher de servir', 'escumadeira', 'concha', 'pegador',
                  'xícara', 'copo americano', 'copo', 'tigela', 'pote', 'lata (350 ml)', 'pacote', 'gomo', 'folha', 'ramo', 'dente', 'cacho']
def medidas_caseiras():
    global _MEDIDAS
    if _MEDIDAS is None:
        caminho = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dados', 'medidas.json')
        try:
            with open(caminho, encoding='utf-8') as f:
                bruto = json.load(f)
            ordem = {m: i for i, m in enumerate(_ORDEM_MEDIDAS)}
            _MEDIDAS = {'plural': bruto['plural'], 'alimentos': {
                nome: [{'nome': m, 'g': g} for m, g in sorted(ms.items(), key=lambda x: ordem.get(x[0], 99))]
                for nome, ms in bruto['alimentos'].items()}}
        except (OSError, ValueError, KeyError):
            _MEDIDAS = {'plural': {}, 'alimentos': {}}
    return _MEDIDAS

@org_bp.route('/api/medidas_plural')
def medidas_plural():
    if 'user_id' not in session: return jsonify({}), 403
    return jsonify(medidas_caseiras()['plural'])

@org_bp.route('/api/get_alimentos')
def get_alimentos():
    if 'user_id' not in session: return jsonify({}), 403
    user_id = session['user_id']
    conn = get_db()
    user_info = conn.execute("SELECT owner_id FROM usuarios WHERE id = ?", (user_id,)).fetchone()
    owner_id = user_info['owner_id'] if user_info and user_info['owner_id'] else None

    query = "SELECT nome, p, c, g, kcal, fibras, sodio, unidade, porcao, grupo, owner_id FROM alimentos WHERE owner_id IS NULL OR owner_id = ?"
    params = [user_id]
    if owner_id:
        query += " OR owner_id = ?"
        params.append(owner_id)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    med = medidas_caseiras()['alimentos']
    return jsonify({row['nome']: {"p": row['p'], "c": row['c'], "g": row['g'], "kcal": row['kcal'], "fibras": row['fibras'], "sodio": row['sodio'], "unidade": row['unidade'], "porcao": row['porcao'], "grupo": row['grupo'] or ("Meus alimentos" if row['owner_id'] else ""),
                                     "medidas": [] if row['owner_id'] else med.get(row['nome'], [])} for row in rows})

@org_bp.route('/api/add_alimento', methods=['POST'])
def add_alimento():
    if 'user_id' not in session: return jsonify({"status": "erro"}), 403
    data = request.json
    dono = None if session.get('role') == 'admin' else session['user_id']
    nome_antigo = data.get('nome_antigo')
    kcal = float(data.get('kcal', 0))
    if kcal == 0: kcal = (float(data.get('p', 0)) * 4) + (float(data.get('c', 0)) * 4) + (float(data.get('g', 0)) * 9)

    conn = get_db()
    if nome_antigo and nome_antigo.strip() != "":
        if dono is None:
            conn.execute("""UPDATE alimentos SET nome = ?, p = ?, c = ?, g = ?, kcal = ?, fibras = ?, sodio = ?, unidade = ?, porcao = ? WHERE nome = ? AND owner_id IS NULL""",
                (data['nome'], data['p'], data['c'], data['g'], kcal, data.get('fibras', 0), data.get('sodio', 0), data.get('unidade', 'g'), data.get('porcao', 100), nome_antigo))
        else:
            conn.execute("""UPDATE alimentos SET nome = ?, p = ?, c = ?, g = ?, kcal = ?, fibras = ?, sodio = ?, unidade = ?, porcao = ? WHERE nome = ? AND owner_id = ?""",
                (data['nome'], data['p'], data['c'], data['g'], kcal, data.get('fibras', 0), data.get('sodio', 0), data.get('unidade', 'g'), data.get('porcao', 100), nome_antigo, dono))
    else:
        conn.execute("""INSERT INTO alimentos (nome, p, c, g, kcal, fibras, sodio, unidade, porcao, owner_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                     (data['nome'], data['p'], data['c'], data['g'], kcal, data.get('fibras', 0), data.get('sodio', 0), data.get('unidade', 'g'), data.get('porcao', 100), dono))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@org_bp.route('/api/org/logo', methods=['POST'])
def salvar_logo():
    """Troca só a logo (usada pelo passo 6 dos primeiros passos e pela tela de perfil)."""
    if session.get('role') not in ['organizacao', 'comum']: return jsonify({"erro": "Apenas o administrador pode alterar."}), 403
    try:
        logo = salvar_imagem((request.get_json(silent=True) or {}).get('logo'), 'logos')
    except ImagemInvalida as e:
        return jsonify({"erro": str(e)}), 400
    if not logo: return jsonify({"erro": "Escolha uma imagem."}), 400
    conn = get_db()
    conn.execute("UPDATE usuarios SET logo = ? WHERE id = ?", (logo, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso", "logo": logo})

@org_bp.route('/api/perfil', methods=['GET', 'POST'])
def gerenciar_perfil():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({}), 403
    conn = get_db()
    owner_id = session['user_id'] if session['role'] in ['organizacao', 'comum'] else session.get('owner_id')
    if request.method == 'POST':
        if session.get('role') == 'funcionario': return jsonify({"erro": "Apenas o administrador pode alterar."}), 403
        data = request.json
        try:
            logo = salvar_imagem(data.get('logo'), 'logos')
        except ImagemInvalida as e:
            conn.close()
            return jsonify({"erro": str(e)}), 400
        cor = data.get('cor_primaria') or '#4d7c0f'
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', cor): cor = '#4d7c0f'  # vai para o CSS do app do aluno
        conn.execute("UPDATE usuarios SET nome_completo = ?, registro_profissional = ?, logo = ?, cor_primaria = ? WHERE id = ?",
                     (data.get('nome_completo'), data.get('registro'), logo, cor, owner_id))
        conn.commit()
        conn.close()
        return jsonify({"status": "sucesso"})
    else:
        user = conn.execute("SELECT nome_completo, registro_profissional, logo, cor_primaria, limite_alunos, plano, vencimento FROM usuarios WHERE id = ?", (owner_id,)).fetchone()
        qtd_alunos = conn.execute("SELECT COUNT(*) FROM alunos WHERE org_id = ?", (owner_id,)).fetchone()[0]
        conn.close()
        
        result = dict(user) if user else {}
        plano = plano_efetivo(result.pop('plano', None), result.pop('vencimento', None))
        result['plano'] = plano
        if plano == 'free':
            result['limite_alunos'] = min(result.get('limite_alunos') or LIMITE_ALUNOS_FREE, LIMITE_ALUNOS_FREE)
        result['qtd_alunos_atual'] = qtd_alunos
        return jsonify(result)

@org_bp.route('/api/org/checkins')
def get_checkins():
    conn = get_db()
    ctx = contexto(conn)
    if not pode_area(ctx, 'clinico'):
        conn.close()
        return jsonify([]), 403
    sql, params = filtro_alunos(ctx)
    checkins = conn.execute(f"""
        SELECT c.id, c.aluno_id, c.data, c.peso, c.feedback, c.status_leitura, a.nome as aluno_nome
        FROM checkins c JOIN alunos a ON c.aluno_id = a.id
        WHERE {sql} ORDER BY c.id DESC
    """, params).fetchall()
    conn.close()
    return jsonify([dict(c) for c in checkins])

@org_bp.route('/api/org/checkin/read/<int:id>', methods=['POST'])
def mark_checkin_read(id):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    conn = get_db()
    ctx = contexto(conn)
    if not pode_area(ctx, 'clinico'):
        conn.close()
        return jsonify({"erro": "Negado"}), 403
    sql, params = filtro_alunos(ctx)
    conn.execute(f"UPDATE checkins SET status_leitura = 1 WHERE id = ? AND aluno_id IN (SELECT a.id FROM alunos a WHERE {sql})", [id] + params)
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@org_bp.route('/api/org/diario')
def get_diario():
    conn = get_db()
    ctx = contexto(conn)
    if not pode_area(ctx, 'dieta'):
        conn.close()
        return jsonify([]), 403
    sql, params = filtro_alunos(ctx)
    diario = conn.execute(f"""
        SELECT d.id, d.aluno_id, d.data, d.descricao, d.analise_ia, d.foto, a.nome as aluno_nome
        FROM diario_alimentar d JOIN alunos a ON d.aluno_id = a.id
        WHERE {sql} ORDER BY d.id DESC
    """, params).fetchall()
    conn.close()
    return jsonify([dict(d) for d in diario])

@org_bp.route('/api/org/treinos_concluidos')
def get_treinos_concluidos():
    conn = get_db()
    ctx = contexto(conn)
    if not pode_area(ctx, 'treino'):
        conn.close()
        return jsonify([]), 403
    sql, params = filtro_alunos(ctx)
    logs = conn.execute(f"""
        SELECT t.id, t.aluno_id, t.data, t.treino_nome, t.status, t.pse, t.dor, t.dor_local, t.obs, a.nome as aluno_nome
        FROM treinos_concluidos t JOIN alunos a ON t.aluno_id = a.id
        WHERE {sql} ORDER BY t.id DESC
    """, params).fetchall()
    conn.close()
    return jsonify([dict(t) for t in logs])

# ==========================================
# ATIVIDADE DOS ALUNOS (frequência, esforço, dor)
# ==========================================
def _treinos_por_semana(conteudo_json):
    """Quantos treinos por semana a ficha vigente pede (um por bloco A, B, C...)."""
    from rotas.personal import ficha_vigente
    try:
        return min(len(ficha_vigente(json.loads(conteudo_json)).get('ficha') or []), 7)
    except (TypeError, ValueError):
        return 0


@org_bp.route('/api/org/atividade')
def atividade():
    """Por aluno: os últimos 14 dias, frequência em 4 semanas contra a ficha, esforço e dor. Mais o resumo da semana."""
    from rotas.corrida import historico as hist_corrida, planilha_vigente, sessoes_com_data
    conn = get_db()
    ctx = contexto(conn)
    if not pode_area(ctx, 'treino'):
        conn.close()
        return jsonify({'erro': 'Acesso negado.'}), 403
    sql, params = filtro_alunos(ctx)
    alunos = conn.execute(f"SELECT a.id, a.nome FROM alunos a WHERE {sql} ORDER BY a.nome COLLATE NOCASE", params).fetchall()
    ids = [a['id'] for a in alunos]
    hoje = datetime.now().date()
    c28, c14 = (hoje - timedelta(days=27)).isoformat(), (hoje - timedelta(days=13)).isoformat()
    marcas = ','.join('?' * len(ids)) or 'NULL'
    treinos = conn.execute(f"""SELECT aluno_id, substr(data, 1, 10) AS dia, status, pse, COALESCE(dor, 0) AS dor FROM treinos_concluidos
                               WHERE aluno_id IN ({marcas}) AND data >= ?""", ids + [c28]).fetchall()
    corridas = conn.execute(f"""SELECT aluno_id, substr(data, 1, 10) AS dia, distancia_km, pse FROM corridas
                                WHERE aluno_id IN ({marcas}) AND data >= ?""", ids + [c28]).fetchall()
    exercicios = conn.execute(f"""SELECT aluno_id, substr(inicio, 1, 10) AS dia FROM saude_exercicios
                                  WHERE aluno_id IN ({marcas}) AND inicio >= ?""", ids + [c28]).fetchall()
    ultimos = {r['aluno_id']: r['u'] for r in conn.execute(f"""SELECT aluno_id, MAX(u) AS u FROM (
        SELECT aluno_id, MAX(substr(data, 1, 10)) AS u FROM treinos_concluidos WHERE aluno_id IN ({marcas}) AND status != 'Descansou' GROUP BY aluno_id
        UNION ALL SELECT aluno_id, MAX(substr(data, 1, 10)) FROM corridas WHERE aluno_id IN ({marcas}) GROUP BY aluno_id
        UNION ALL SELECT aluno_id, MAX(substr(inicio, 1, 10)) FROM saude_exercicios WHERE aluno_id IN ({marcas}) GROUP BY aluno_id) GROUP BY aluno_id""", ids * 3)}
    metas = {r['aluno_id']: _treinos_por_semana(r['conteudo_json'])
             for r in conn.execute(f"SELECT aluno_id, conteudo_json FROM treinos WHERE aluno_id IN ({marcas})", ids)}
    # Corrida: sessões por semana da planilha vigente (média), somadas à meta
    for a_id in ids:
        v = planilha_vigente(hist_corrida(conn, a_id))
        if v and v.get('semanas'):
            n = sum(1 for s in sessoes_com_data(v) if s['tipo'] != 'descanso') / len(v['semanas'])
            metas[a_id] = min(7, (metas.get(a_id) or 0) + round(n))
    conn.close()

    por_aluno = {i: {'treinos': [], 'corridas': [], 'relogio': set()} for i in ids}
    for e in exercicios:
        por_aluno[e['aluno_id']]['relogio'].add(e['dia'])
    for t in treinos:
        por_aluno[t['aluno_id']]['treinos'].append(t)
    for c in corridas:
        por_aluno[c['aluno_id']]['corridas'].append(c)

    dias14 = [(hoje - timedelta(days=13 - i)).isoformat() for i in range(14)]
    c7, c7_ant = (hoje - timedelta(days=6)).isoformat(), (hoje - timedelta(days=13)).isoformat()
    lista = []
    for a in alunos:
        tr, co = por_aluno[a['id']]['treinos'], por_aluno[a['id']]['corridas']
        feitos = [t for t in tr if t['status'] != 'Descansou']
        dias = []
        for dia in dias14:
            t_dia = [t for t in tr if t['dia'] == dia]
            c_dia = [c for c in co if c['dia'] == dia]
            tipo = 'treino' if any(t['status'] != 'Descansou' for t in t_dia) else 'corrida' if c_dia else 'descanso' if t_dia else None
            if tipo == 'treino' and c_dia:
                tipo = 'treino_corrida'
            elif tipo in (None, 'descanso') and dia in por_aluno[a['id']]['relogio']:
                tipo = 'exercicio'  # outro exercício registrado pelo relógio (bike, natação, futebol...)
            dias.append({'data': dia, 'tipo': tipo, 'dor': any(t['dor'] for t in t_dia)})
        sessoes28 = len(feitos) + len(co)
        meta = metas.get(a['id']) or 0
        pses = [x['pse'] for x in feitos + list(co) if x['pse'] and x['dia'] >= c14]
        dores = sum(1 for t in tr if t['dor'] and t['dia'] >= c14)
        ultimo = ultimos.get(a['id'])
        parado = (hoje - datetime.strptime(ultimo, '%Y-%m-%d').date()).days if ultimo else None
        freq = round(sessoes28 / (meta * 4) * 100) if meta else None
        if dores: status = 'dor'
        elif parado is None or parado >= 7: status = 'parado'
        elif not meta: status = 'sem_meta'
        elif freq < 60: status = 'abaixo'
        else: status = 'no_ritmo'
        lista.append({'id': a['id'], 'nome': a['nome'], 'dias': dias, 'sessoes_7d': sum(1 for x in feitos + list(co) if x['dia'] >= c7),
                      'sessoes_28d': sessoes28, 'meta_semana': meta, 'frequencia_pct': freq,
                      'km_7d': round(sum(c['distancia_km'] or 0 for c in co if c['dia'] >= c7), 1),
                      'pse_medio': round(sum(pses) / len(pses), 1) if pses else None, 'dores_14d': dores,
                      'ultimo': ultimo, 'dias_parado': parado, 'status': status})

    todas = [(t['dia'], t, 'treino') for t in treinos if t['status'] != 'Descansou'] + [(c['dia'], c, 'corrida') for c in corridas]
    semana = [x for x in todas if x[0] >= c7]
    anterior = [x for x in todas if c7_ant <= x[0] < c7]
    pses7 = [x[1]['pse'] for x in semana if x[1]['pse']]
    resumo = {'sessoes_7d': len(semana), 'sessoes_7d_anterior': len(anterior),
              'ativos_7d': len({x[1]['aluno_id'] for x in semana}), 'alunos': len(alunos),
              'pse_medio_7d': round(sum(pses7) / len(pses7), 1) if pses7 else None,
              'dores_7d': sum(1 for t in treinos if t['dor'] and t['dia'] >= c7),
              'km_7d': round(sum(c['distancia_km'] or 0 for c in corridas if c['dia'] >= c7), 1)}
    return jsonify({'resumo': resumo, 'alunos': lista, 'dias': dias14})


def telefone_whatsapp(tel):
    """Número no formato do wa.me (só dígitos, com DDI). Sem DDI, assume Brasil."""
    d = re.sub(r'\D', '', str(tel or ''))
    if len(d) in (10, 11):
        d = '55' + d
    return d if 12 <= len(d) <= 15 else ''


@org_bp.route('/api/org/aluno_contato/<int:aluno_id>')
def aluno_contato(aluno_id):
    """Nome e WhatsApp (da anamnese) para mandar mensagem ao aluno."""
    conn = get_db()
    if not pode_aluno(conn, aluno_id):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    a = conn.execute("SELECT nome, anamnese FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    conn.close()
    try:
        ana = json.loads(a['anamnese']) if a['anamnese'] else {}
    except (TypeError, ValueError):
        ana = {}
    return jsonify({'nome': a['nome'], 'primeiro_nome': (a['nome'] or '').split(' ')[0], 'whatsapp': telefone_whatsapp(ana.get('telefone'))})


@org_bp.route('/api/treino/semana_leve', methods=['POST'])
def semana_leve():
    """Uma semana com ~40% menos séries a partir de hoje; no 8º dia a ficha de antes volta sozinha.
    Grava duas versões no histórico: a leve (hoje a +6 dias) e a cópia da atual (a partir do 8º dia)."""
    from rotas.personal import ficha_vigente
    import copy
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        if not aluno_e_da_org(conn, data.get('aluno_id'), 'treino'):
            return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
        aluno_id = int(data['aluno_id'])
        row = conn.execute("SELECT conteudo_json FROM treinos WHERE aluno_id = ?", (aluno_id,)).fetchone()
        try:
            hist = json.loads(row['conteudo_json']) if row else []
        except (TypeError, ValueError):
            hist = []
        if not isinstance(hist, list):
            hist = [hist]
        hoje = datetime.now().date()
        vig = ficha_vigente(hist, hoje.isoformat())
        if not vig.get('ficha'):
            return jsonify({'erro': 'O aluno não tem ficha de treino valendo hoje.'}), 400
        if vig.get('semana_leve'):
            return jsonify({'erro': f"O aluno já está em semana leve até {vig['fim'][8:10]}/{vig['fim'][5:7]}."}), 400
        fator = 0.6
        leve = copy.deepcopy(vig)
        for bloco in leve['ficha']:
            for ex in (bloco or {}).get('exercicios') or []:
                m = re.match(r'\s*(\d+)', str(ex.get('series') or ''))
                if m:
                    n = int(m.group(1))
                    ex['series'] = str(max(1, round(n * (0.7 if ex.get('tipo') == 'cardio' else fator))))
            bloco['foco'] = ('Semana leve · ' + (bloco.get('foco') or '')).strip(' ·')[:60]
        fim = hoje + timedelta(days=6)
        agora = datetime.now().strftime('%d/%m/%Y %H:%M')
        leve.update({'inicio': hoje.isoformat(), 'fim': fim.isoformat(), 'semana_leve': True, 'data_salvo': agora})
        volta = copy.deepcopy(vig)
        volta.update({'inicio': (fim + timedelta(days=1)).isoformat(), 'data_salvo': agora})
        volta.pop('semana_leve', None)
        if volta.get('fim') and volta['fim'] < volta['inicio']:
            volta['fim'] = None
        hist += [leve, volta]
        if row:
            conn.execute("UPDATE treinos SET conteudo_json = ?, data_atualizacao = ? WHERE aluno_id = ?",
                         (json.dumps(hist), datetime.now().strftime('%Y-%m-%d %H:%M:%S'), aluno_id))
        conn.commit()
        return jsonify({'status': 'sucesso', 'fim': fim.isoformat()})
    finally:
        conn.close()


@org_bp.route('/api/org/atividade/registros')
def atividade_registros():
    """Treinos, corridas e exercícios do relógio, do mais novo para o mais antigo, com filtro e paginação."""
    conn = get_db()
    ctx = contexto(conn)
    if not pode_area(ctx, 'treino'):
        conn.close()
        return jsonify({'erro': 'Acesso negado.'}), 403
    sql, params = filtro_alunos(ctx)
    filtro = request.args.get('filtro', 'todos')
    try:
        limite, offset = min(int(request.args.get('limite', 30)), 100), max(int(request.args.get('offset', 0)), 0)
    except ValueError:
        limite, offset = 30, 0
    extra, extra_p = '', []
    if request.args.get('aluno_id', '').isdigit():
        extra, extra_p = ' AND x.aluno_id = ?', [int(request.args['aluno_id'])]
    onde = {'dor': " AND x.dor = 1", 'comentario': " AND COALESCE(x.obs, '') != ''", 'corrida': " AND x.tipo = 'corrida'",
            'treino': " AND x.tipo = 'treino'", 'relogio': " AND x.tipo = 'relogio'"}.get(filtro, '')
    linhas = conn.execute(f"""SELECT x.*, a.nome AS aluno_nome FROM (
            SELECT 'treino' AS tipo, id, aluno_id, data, treino_nome AS titulo, status, pse, COALESCE(dor, 0) AS dor, dor_local, obs,
                   duracao AS duracao_min, NULL AS distancia_km, NULL AS fc_media, NULL AS fonte
            FROM treinos_concluidos
            UNION ALL
            SELECT 'corrida', id, aluno_id, data, NULL, NULL, pse, 0, NULL, obs, duracao_min, distancia_km, fc_media, fonte FROM corridas
            UNION ALL
            SELECT 'relogio', rowid, aluno_id, inicio, tipo, NULL, NULL, 0, NULL, NULL, duracao_min, distancia_km, fc_media, 'relogio' FROM saude_exercicios
        ) x JOIN alunos a ON a.id = x.aluno_id
        WHERE {sql}{extra}{onde} ORDER BY x.data DESC, x.id DESC LIMIT ? OFFSET ?""", params + extra_p + [limite + 1, offset]).fetchall()
    conn.close()
    from rotas.saude import TIPOS as TIPOS_RELOGIO
    registros = [dict(r) for r in linhas[:limite]]
    for r in registros:
        if r['tipo'] == 'relogio':
            r['titulo'] = TIPOS_RELOGIO.get(r['titulo'], 'Exercício')
    return jsonify({'registros': registros, 'mais': len(linhas) > limite})


@org_bp.route('/api/org/financas', methods=['GET', 'POST'])
def api_org_financas():
    if session.get('role') not in ['organizacao', 'comum']: return jsonify({'erro': 'Negado'}), 403
    owner_id = session['user_id']
    conn = get_db()
    if request.method == 'POST':
        data = request.json
        conn.execute("INSERT INTO org_financas (owner_id, data, tipo, descricao, valor) VALUES (?, ?, ?, ?, ?)",
                     (owner_id, data['data'], data['tipo'], data['descricao'], data['valor']))
        conn.commit()
        conn.close()
        return jsonify({'status': 'sucesso'})
    # mensalidade = lançamento criado ao marcar uma mensalidade como paga (tela Mensalidades)
    transacoes = conn.execute("""SELECT f.*, EXISTS(SELECT 1 FROM mensalidade_pagamentos m WHERE m.lancamento_id = f.id) AS mensalidade
                                FROM org_financas f WHERE f.owner_id = ? ORDER BY f.data DESC, f.id DESC""", (owner_id,)).fetchall()
    conn.close()
    return jsonify([dict(t) for t in transacoes])

@org_bp.route('/api/org/financas/<int:id>', methods=['DELETE'])
def api_org_financas_delete(id):
    if session.get('role') not in ['organizacao', 'comum']: return jsonify({'erro': 'Negado'}), 403
    conn = get_db()
    if conn.execute("SELECT 1 FROM org_financas WHERE id = ? AND owner_id = ?", (id, session['user_id'])).fetchone():
        # apagar a receita de uma mensalidade desfaz o pagamento dela (volta a ficar em aberto)
        conn.execute("DELETE FROM mensalidade_pagamentos WHERE lancamento_id = ? AND org_id = ?", (id, session['user_id']))
    conn.execute("DELETE FROM org_financas WHERE id = ? AND owner_id = ?", (id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'status': 'sucesso'})

@org_bp.route('/api/org/link_aluno/<int:aluno_id>', methods=['POST'])
def gerar_link_aluno(aluno_id):
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return jsonify({"erro": "Negado"}), 403
    conn = get_db()
    if not aluno_e_da_org(conn, aluno_id):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    aluno = conn.execute("SELECT token_compartilhamento FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    if not aluno: return jsonify({"erro": "Aluno não encontrado"}), 404
    token = aluno['token_compartilhamento']
    if not token:
        token = str(uuid.uuid4())
        conn.execute("UPDATE alunos SET token_compartilhamento = ? WHERE id = ?", (token, aluno_id))
        conn.commit()
    conn.close()
    return jsonify({"link": request.host_url + 'aluno/' + token})

# ==========================================
# EQUIPE: RESPONSÁVEIS E RESUMO
# ==========================================
@org_bp.route('/api/org/aluno/<int:aluno_id>/responsaveis', methods=['PUT'])
def definir_responsaveis(aluno_id):
    """Dono ou recepção escolhem quem da equipe atende o aluno."""
    conn = get_db()
    ctx = contexto(conn)
    if not ctx or not (ctx['dono'] or ctx['funcao'] == 'recepcao'):
        conn.close()
        return jsonify({"erro": "Só o dono da conta ou a recepção distribuem alunos."}), 403
    if not pode_aluno(conn, aluno_id, ctx=ctx):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    ids = {int(i) for i in (request.get_json(silent=True) or {}).get('ids', []) if str(i).isdigit()}
    validos = {r['id'] for r in conn.execute("SELECT id FROM usuarios WHERE owner_id = ? AND role = 'funcionario'", (ctx['org_id'],))}
    conn.execute("DELETE FROM aluno_responsaveis WHERE aluno_id = ?", (aluno_id,))
    conn.executemany("INSERT INTO aluno_responsaveis (aluno_id, usuario_id) VALUES (?, ?)", [(aluno_id, i) for i in ids & validos])
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@org_bp.route('/api/org/equipe_resumo')
def equipe_resumo():
    """Carteira e pendências de cada membro da equipe, para o dono acompanhar."""
    if session.get('role') != 'organizacao': return jsonify([]), 403
    org_id = session['user_id']
    conn = get_db()
    membros = conn.execute("SELECT id, nome_completo, username, funcao, ve_todos, status FROM usuarios WHERE owner_id = ? AND role = 'funcionario' ORDER BY nome_completo", (org_id,)).fetchall()
    corte = datetime.now().strftime('%Y-%m-%d')
    resumo = []
    for m in membros:
        if m['ve_todos'] or m['funcao'] == 'recepcao':
            filtro, params = "a.org_id = ?", [org_id]
        else:
            filtro, params = "a.org_id = ? AND a.id IN (SELECT aluno_id FROM aluno_responsaveis WHERE usuario_id = ?)", [org_id, m['id']]
        alunos = conn.execute(f"SELECT COUNT(*) FROM alunos a WHERE {filtro}", params).fetchone()[0]
        feedbacks = conn.execute(f"SELECT COUNT(*) FROM checkins c JOIN alunos a ON a.id = c.aluno_id WHERE {filtro} AND c.status_leitura = 0", params).fetchone()[0]
        parados = conn.execute(f"""SELECT COUNT(*) FROM alunos a WHERE {filtro} AND NOT EXISTS (
                                     SELECT 1 FROM treinos_concluidos t WHERE t.aluno_id = a.id AND t.data >= date(?, '-7 days'))""", params + [corte]).fetchone()[0]
        resumo.append({"id": m['id'], "nome": m['nome_completo'] or m['username'], "funcao": FUNCOES.get(m['funcao'] or 'completo', FUNCOES['completo'])['nome'],
                       "ve_todos": bool(m['ve_todos']) or m['funcao'] == 'recepcao', "ativo": m['status'] != 0,
                       "alunos": alunos, "feedbacks_pendentes": feedbacks, "sem_treinar_7d": parados})
    sem_resp = conn.execute("""SELECT COUNT(*) FROM alunos a WHERE a.org_id = ? AND NOT EXISTS
                               (SELECT 1 FROM aluno_responsaveis r WHERE r.aluno_id = a.id)""", (org_id,)).fetchone()[0]
    conn.close()
    return jsonify({"membros": resumo, "alunos_sem_responsavel": sem_resp})

# ==========================================
# PROGRESSÃO DE CARGA
# ==========================================
@org_bp.route('/api/org/progressao/<int:aluno_id>')
def progressao_aluno(aluno_id):
    """Por exercício: carga máxima, 1RM estimado (Epley) e volume em cada treino registrado."""
    conn = get_db()
    if not aluno_e_da_org(conn, aluno_id, 'treino'):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    linhas = conn.execute("""SELECT exercicio, concluido_id, substr(data, 1, 10) AS dia, MAX(carga) AS carga_max,
                                    MAX(carga * (1 + reps / 30.0)) AS rm_est, SUM(carga * reps) AS volume, COUNT(*) AS series
                             FROM treino_series WHERE aluno_id = ? AND carga > 0 AND reps > 0 AND COALESCE(tipo, 'forca') = 'forca'
                             GROUP BY exercicio, concluido_id ORDER BY concluido_id""", (aluno_id,)).fetchall()
    cardio = conn.execute("""SELECT s.exercicio, substr(s.data, 1, 10) AS dia, s.duracao, s.distancia, s.fc, t.pse
                            FROM treino_series s LEFT JOIN treinos_concluidos t ON t.id = s.concluido_id
                            WHERE s.aluno_id = ? AND s.tipo = 'cardio' ORDER BY s.id""", (aluno_id,)).fetchall()
    esforco = {r['id']: r['pse'] for r in conn.execute("SELECT id, pse FROM treinos_concluidos WHERE aluno_id = ? AND pse IS NOT NULL", (aluno_id,))}
    conn.close()
    exercicios = {}
    for l in linhas:
        exercicios.setdefault(l['exercicio'], []).append({"data": l['dia'], "carga_max": l['carga_max'], "rm_est": round(l['rm_est'], 1),
                                                          "volume": round(l['volume'], 1), "series": l['series'], "pse": esforco.get(l['concluido_id'])})
    resultado = []
    for nome, sessoes in exercicios.items():
        sessoes = sessoes[-30:]
        primeira, ultima = sessoes[0], sessoes[-1]
        resultado.append({"exercicio": nome, "sessoes": sessoes, "treinos": len(sessoes),
                          "carga_atual": ultima['carga_max'], "recorde": max(x['carga_max'] for x in sessoes),
                          "evolucao_pct": round((ultima['rm_est'] / primeira['rm_est'] - 1) * 100, 1) if primeira['rm_est'] else 0,
                          "ultimo": ultima['data'], "tipo": "forca"})
    resultado.sort(key=lambda e: (-e['treinos'], e['exercicio']))
    por_cardio = {}
    for c in cardio:
        pace = round(c['duracao'] / c['distancia'], 2) if c['distancia'] else None
        por_cardio.setdefault(c['exercicio'], []).append({"data": c['dia'], "duracao": c['duracao'], "distancia": c['distancia'],
                                                          "fc": c['fc'], "pace": pace, "pse": c['pse']})
    for nome, sessoes in por_cardio.items():
        sessoes = sessoes[-30:]
        paces = [x['pace'] for x in sessoes if x['pace']]
        resultado.append({"exercicio": nome, "tipo": "cardio", "sessoes": sessoes, "treinos": len(sessoes), "ultimo": sessoes[-1]['data'],
                          "distancia_total": round(sum(x['distancia'] or 0 for x in sessoes), 2),
                          "melhor_pace": min(paces) if paces else None, "pace_atual": sessoes[-1]['pace']})
    return jsonify(resultado)

# ==========================================
# CONDICIONAMENTO, FADIGA E FORMA
# ==========================================
@org_bp.route('/api/org/carga/<int:aluno_id>')
def carga_aluno(aluno_id):
    """Carga interna (PSE da sessão x minutos) em médias móveis: condicionamento (42 dias), fadiga (7 dias) e forma (a diferença)."""
    conn = get_db()
    if not aluno_e_da_org(conn, aluno_id, 'treino'):
        conn.close()
        return jsonify(NAO_ENCONTRADO[0]), NAO_ENCONTRADO[1]
    linhas = conn.execute("""SELECT substr(data, 1, 10) AS dia, SUM(COALESCE(duracao, 0) * COALESCE(pse, 5)) AS carga,
                                    SUM(CASE WHEN pse IS NULL THEN 1 ELSE 0 END) AS sem_pse, COUNT(*) AS sessoes
                             FROM treinos_concluidos WHERE aluno_id = ? AND duracao > 0 GROUP BY dia ORDER BY dia""", (aluno_id,)).fetchall()
    # corridas e outros exercícios do relógio somam na mesma carga
    from rotas.analise import cargas_corrida
    from rotas.saude import cargas_relogio
    outras = cargas_corrida(conn, aluno_id, '0000') + cargas_relogio(conn, aluno_id, '0000')
    conn.close()
    por_dia = {l['dia']: l['carga'] for l in linhas}
    for c in outras:
        por_dia[c['dia']] = por_dia.get(c['dia'], 0) + c['carga']
    if not por_dia:
        return jsonify({"dias": []})
    hoje = datetime.now().date()
    dia = datetime.strptime(min(por_dia), '%Y-%m-%d').date()
    ctl = atl = 0.0
    dias = []
    while dia <= hoje:
        carga = por_dia.get(dia.isoformat(), 0)
        ctl += (carga - ctl) / 42
        atl += (carga - atl) / 7
        dias.append({"data": dia.isoformat(), "carga": round(carga), "condicionamento": round(ctl, 1),
                     "fadiga": round(atl, 1), "forma": round(ctl - atl, 1)})
        dia += timedelta(days=1)
    ultimo = dias[-1]
    razao = ultimo['forma'] / ultimo['condicionamento'] if ultimo['condicionamento'] else 0
    if ultimo['condicionamento'] < 1: status = {"nivel": "down", "texto": "Sem treinos recentes"}
    elif razao < -0.3: status = {"nivel": "down", "texto": "Fadiga alta: considere aliviar a carga"}
    elif razao < -0.1: status = {"nivel": "", "texto": "Treinando forte: bom para evoluir"}
    elif razao <= 0.25: status = {"nivel": "up", "texto": "Equilibrado: recuperado e treinando"}
    else: status = {"nivel": "", "texto": "Descansado: dá para subir o volume"}
    return jsonify({"dias": dias[-90:], "atual": ultimo, "status": status, "sessoes": sum(l['sessoes'] for l in linhas), "outras": len(outras),
                    "sem_pse": sum(l['sem_pse'] for l in linhas)})
