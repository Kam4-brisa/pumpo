from flask import Blueprint, request, jsonify, session
from werkzeug.security import generate_password_hash
import uuid
import json
from datetime import datetime, timedelta

# Importar a nossa ligação à base de dados
from db import get_db, criar_aluno_demo, NOME_ALUNO_DEMO
from rotas.ia import LIMITE_ALUNOS_FREE

# Criar o Blueprint do Admin
admin_bp = Blueprint('admin', __name__)

# ==========================================
# ROTAS DO ADMIN MASTER 
# ==========================================
@admin_bp.route('/api/admin/criar_completo', methods=['POST'])
def criar_completo():
    if session.get('role') != 'admin': return jsonify({"erro": "Acesso Negado"}), 403
    data = request.json
    senha_hash = generate_password_hash(data['senha'])
    vencimento_inicial = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    limite_telas = int(data.get('limite_conexoes', 1))
    limite_alunos = int(data.get('limite_alunos', 5)) 
    plano = 'pago' if data.get('plano') == 'pago' else 'free'
    if plano == 'free': limite_alunos = min(limite_alunos, LIMITE_ALUNOS_FREE)
    
    conn = get_db()
    try:
        cursor = conn.execute('''INSERT INTO usuarios (username, senha, role, nome_completo, documento, limite_licencas, limite_conexoes, limite_alunos, status, vencimento, instagram, observacao, plano, cor_primaria) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, '#4d7c0f')''',
            (data['username'], senha_hash, data['role'], data.get('nome_completo',''), data.get('documento',''), data.get('limite_licencas', 5), limite_telas, limite_alunos, vencimento_inicial, data.get('instagram',''), data.get('observacao',''), plano))
        novo_org_id = cursor.lastrowid
        if data['role'] in ['organizacao', 'comum']:
            criar_aluno_demo(conn, novo_org_id)
        conn.commit()
        return jsonify({"status": "sucesso"})
    except Exception: return jsonify({"erro": "Usuário já existe!"}), 400
    finally: conn.close()

@admin_bp.route('/api/admin/listar_orgs')
def listar_orgs():
    if session.get('role') != 'admin': return jsonify([]), 403
    conn = get_db()
    try:
        orgs = conn.execute("SELECT * FROM usuarios WHERE role IN ('organizacao', 'comum')").fetchall()
        lista = []
        for o in orgs:
            item = dict(o)
            # hash de senha, sessões e 2FA não saem do servidor
            item['dois_fatores'] = bool(item.get('totp_segredo'))
            for campo in ('senha', 'sessoes_ativas', 'totp_segredo', 'totp_pendente', 'totp_ultimo', 'totp_recuperacao', 'google_id'):
                item.pop(campo, None)
            item['licencas_usadas'] = conn.execute('SELECT COUNT(*) FROM usuarios WHERE owner_id = ?', (o['id'],)).fetchone()[0]
            item['qtd_alunos'] = conn.execute('SELECT COUNT(*) FROM alunos WHERE org_id = ?', (o['id'],)).fetchone()[0]
            lista.append(item)
        conn.close()
        return jsonify(lista)
    except Exception as e:
        conn.close()
        return jsonify({"erro": str(e)}), 500

@admin_bp.route('/api/admin/funil')
def funil():
    """Funil de ativação: de cadastro até pagante, contando contas (não alunos). Aluno de exemplo não conta.
    Contas sem data de cadastro (anteriores ao registro dela) só aparecem em "Tudo"."""
    if session.get('role') != 'admin': return jsonify({}), 403
    dias = request.args.get('dias', type=int) or 0
    filtro, args = '', []
    if dias > 0:
        filtro, args = ' AND u.criado_em >= ?', [(datetime.now() - timedelta(days=dias)).isoformat(timespec='seconds')]
    conn = get_db()
    contas = f"FROM usuarios u WHERE u.role IN ('organizacao', 'comum'){filtro}"
    reais = "SELECT 1 FROM alunos a WHERE a.org_id = u.id AND a.nome != ?"
    entrou = """(EXISTS (SELECT 1 FROM aluno_sessoes s WHERE s.aluno_id = a.id)
                 OR EXISTS (SELECT 1 FROM treinos_concluidos c WHERE c.aluno_id = a.id))"""

    def conta(extra='', *mais):
        return conn.execute(f"SELECT COUNT(*) {contas} {extra}", (*args, *mais)).fetchone()[0]

    etapas = [
        ('Cadastros', conta()),
        ('Cadastrou aluno', conta(f"AND EXISTS ({reais})", NOME_ALUNO_DEMO)),
        ('Montou plano', conta(f"""AND EXISTS ({reais} AND (EXISTS (SELECT 1 FROM dietas d WHERE d.aluno_id = a.id)
                                 OR EXISTS (SELECT 1 FROM treinos t WHERE t.aluno_id = a.id)))""", NOME_ALUNO_DEMO)),
        # quem entrou antes do código de acesso existir também conta como enviado
        ('Enviou o app', conta(f"AND EXISTS ({reais} AND (a.codigo_acesso IS NOT NULL OR {entrou}))", NOME_ALUNO_DEMO)),
        ('Aluno entrou', conta(f"AND EXISTS ({reais} AND {entrou})", NOME_ALUNO_DEMO)),
        # contas antigas têm plano 'pago' sem pagar: pagante é quem tem assinatura ativa
        ('Pagante', conta("AND EXISTS (SELECT 1 FROM assinaturas s WHERE s.user_id = u.id AND s.status = 'ativa')")),
    ]
    conn.close()
    return jsonify({"dias": dias, "etapas": [{"nome": n, "qtd": q} for n, q in etapas]})

@admin_bp.route('/api/admin/org_alunos/<int:org_id>')
def listar_alunos_da_org(org_id):
    if session.get('role') != 'admin': return jsonify([]), 403
    conn = get_db()
    alunos = conn.execute("SELECT nome, objetivo, peso_inicial FROM alunos WHERE org_id = ?", (org_id,)).fetchall()
    conn.close()
    return jsonify([dict(a) for a in alunos])

@admin_bp.route('/api/admin/edit_org/<int:id>', methods=['PUT'])
def edit_org(id):
    if session.get('role') != 'admin': return jsonify({"erro": "Acesso Negado"}), 403
    data = request.json
    conn = get_db()
    limite_alunos = int(data.get('limite_alunos', 5)) 
    atual = conn.execute("SELECT plano FROM usuarios WHERE id = ?", (id,)).fetchone()
    plano = data.get('plano') or (atual['plano'] if atual and atual['plano'] else 'free')
    plano = 'pago' if plano == 'pago' else 'free'
    if plano == 'free': limite_alunos = min(limite_alunos, LIMITE_ALUNOS_FREE)

    try:
        conn.execute("UPDATE usuarios SET plano=? WHERE id=?", (plano, id))
        if data.get('senha') and data['senha'].strip() != '':
            conn.execute("UPDATE usuarios SET nome_completo=?, username=?, senha=?, documento=?, limite_licencas=?, limite_conexoes=?, limite_alunos=?, instagram=?, observacao=? WHERE id=?", 
                         (data['nome_completo'], data['username'], generate_password_hash(data['senha']), data['documento'], data['limite_licencas'], data['limite_conexoes'], limite_alunos, data.get('instagram',''), data.get('observacao',''), id))
        else:
            conn.execute("UPDATE usuarios SET nome_completo=?, username=?, documento=?, limite_licencas=?, limite_conexoes=?, limite_alunos=?, instagram=?, observacao=? WHERE id=?", 
                         (data['nome_completo'], data['username'], data['documento'], data['limite_licencas'], data['limite_conexoes'], limite_alunos, data.get('instagram',''), data.get('observacao',''), id))
        conn.commit()
        return jsonify({"status": "sucesso"})
    except Exception: return jsonify({"erro": "Usuário já existe!"}), 400
    finally: conn.close()

@admin_bp.route('/api/admin/desligar_2fa/<int:id>', methods=['POST'])
def desligar_2fa(id):
    """Profissional perdeu o celular e os códigos de recuperação: o admin desliga a verificação em duas etapas."""
    if session.get('role') != 'admin': return jsonify({"erro": "Acesso Negado"}), 403
    conn = get_db()
    conn.execute("""UPDATE usuarios SET totp_segredo = NULL, totp_pendente = NULL, totp_ultimo = NULL, totp_recuperacao = NULL
                    WHERE id = ? AND role != 'admin'""", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@admin_bp.route('/api/admin/alterar_validade', methods=['POST'])
def alterar_validade():
    if session.get('role') != 'admin': return jsonify({"erro": "Acesso Negado"}), 403
    data = request.json
    conn = get_db()
    user = conn.execute("SELECT vencimento, status FROM usuarios WHERE id = ?", (data.get('id'),)).fetchone()
    if not user: return jsonify({'erro': 'Usuário não encontrado'}), 404

    vencimento_atual = datetime.strptime(user['vencimento'], '%Y-%m-%d') if user['vencimento'] else datetime.now()
    if vencimento_atual < datetime.now(): vencimento_atual = datetime.now()

    n_status, n_v = 1, vencimento_atual
    if data.get('acao') == '7': n_v = vencimento_atual + timedelta(days=7)
    elif data.get('acao') == '30': n_v = vencimento_atual + timedelta(days=30)
    elif data.get('acao') == 'vencido': n_v = datetime.now() - timedelta(days=1); n_status = 0
    elif data.get('acao') == 'inativo': n_v = vencimento_atual; n_status = 0
    elif data.get('acao') == 'ativo': n_status = 1

    conn.execute("UPDATE usuarios SET status = ?, vencimento = ? WHERE id = ?", (n_status, n_v.strftime('%Y-%m-%d'), data.get('id')))
    conn.commit()
    conn.close()
    return jsonify({'sucesso': True})

@admin_bp.route('/api/admin/deletar_usuario/<int:id>', methods=['DELETE'])
def deletar_usuario(id):
    if session.get('role') != 'admin': return jsonify({"erro": "Acesso Negado"}), 403
    conn = get_db()
    # LGPD: some tudo dos alunos e da conta; assinaturas e ia_registro ficam como registro de cobrança
    alunos = "SELECT id FROM alunos WHERE org_id = ?"
    for tabela in ('evolucao', 'dietas', 'treinos', 'checkins', 'diario_alimentar', 'treinos_concluidos',
                   'treino_series', 'aluno_responsaveis', 'ia_contador', 'agenda_aulas'):
        conn.execute(f"DELETE FROM {tabela} WHERE aluno_id IN ({alunos})", (id,))
    conn.execute("DELETE FROM aluno_responsaveis WHERE usuario_id = ? OR usuario_id IN (SELECT id FROM usuarios WHERE owner_id = ?)", (id, id))
    for tabela, col in (('agenda_aulas', 'org_id'), ('exercicios_midia', 'org_id'), ('modelos', 'owner_id'),
                        ('org_financas', 'owner_id'), ('alimentos', 'owner_id')):
        conn.execute(f"DELETE FROM {tabela} WHERE {col} = ?", (id,))
    conn.execute("DELETE FROM alunos WHERE org_id = ?", (id,))
    conn.execute("DELETE FROM usuarios WHERE owner_id = ?", (id,))
    conn.execute("DELETE FROM usuarios WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return jsonify({'sucesso': True})

@admin_bp.route('/api/admin/financas', methods=['GET'])
def get_financas():
    if session.get('role') != 'admin': return jsonify({'erro': 'Acesso negado'}), 403
    conn = get_db()
    transacoes = [dict(row) for row in conn.execute("SELECT * FROM financas ORDER BY id ASC").fetchall()]
    metas = dict(conn.execute("SELECT mrr, ads FROM metas_financeiras WHERE id = 1").fetchone() or {'mrr': 5000, 'ads': 500})
    conn.close()
    return jsonify({'transacoes': transacoes, 'metas': metas})

@admin_bp.route('/api/admin/financas/transacao', methods=['POST', 'DELETE'])
def gerir_transacao():
    if session.get('role') != 'admin': return jsonify({'erro': 'Acesso negado'}), 403
    conn = get_db()
    if request.method == 'POST':
        conn.execute("INSERT INTO financas (data, tipo, descricao, valor) VALUES (?, ?, ?, ?)", (request.json['data'], request.json['tipo'], request.json['desc'], request.json['valor']))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

@admin_bp.route('/api/admin/financas/transacao/<int:id>', methods=['DELETE'])
def delete_transacao(id):
    if session.get('role') != 'admin': return jsonify({'erro': 'Acesso negado'}), 403
    conn = get_db()
    conn.execute("DELETE FROM financas WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

@admin_bp.route('/api/admin/financas/metas', methods=['PUT'])
def update_metas():
    if session.get('role') != 'admin': return jsonify({'erro': 'Acesso negado'}), 403
    conn = get_db()
    conn.execute("UPDATE metas_financeiras SET mrr = ?, ads = ? WHERE id = 1", (request.json['mrr'], request.json['ads']))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

@admin_bp.route('/api/admin/parceiros', methods=['GET', 'POST'])
def admin_parceiros():
    if session.get('role') != 'admin': return jsonify({'erro': 'Acesso Negado'}), 403
    conn = get_db()
    if request.method == 'POST':
        data = request.json
        conn.execute("INSERT INTO parceiros_produtos (loja, categoria, titulo, preco, imagem, link) VALUES (?, ?, ?, ?, ?, ?)",
                     (data.get('loja',''), data.get('categoria',''), data.get('titulo',''), data.get('preco',''), data.get('imagem',''), data.get('link','')))
        conn.commit()
        conn.close()
        return jsonify({'status': 'sucesso'})
    produtos = conn.execute("SELECT * FROM parceiros_produtos ORDER BY categoria, loja, titulo").fetchall()
    conn.close()
    return jsonify([dict(p) for p in produtos])

@admin_bp.route('/api/admin/parceiros/<int:id>', methods=['DELETE'])
def deletar_parceiro(id):
    if session.get('role') != 'admin': return jsonify({'erro': 'Acesso Negado'}), 403
    conn = get_db()
    conn.execute("DELETE FROM parceiros_produtos WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'sucesso'})