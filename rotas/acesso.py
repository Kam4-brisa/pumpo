"""Quem pode ver e mexer em cada aluno.

- Dono da conta (role 'comum' ou 'organizacao'): vê e mexe em todos os alunos da conta.
- Membro da equipe (role 'funcionario'): vê só os alunos pelos quais é responsável,
  a menos que o dono tenha liberado "ver todos". O que ele pode mexer depende da função:
    completo  -> dieta, treino e avaliação
    nutricao  -> dieta e avaliação
    treino    -> treino e avaliação
    recepcao  -> cadastra alunos, envia link e distribui responsáveis; não abre dieta/treino/avaliação
"""
from flask import session

FUNCOES = {
    'completo': {'nome': 'Completo', 'areas': {'dieta', 'treino', 'clinico'}},
    'nutricao': {'nome': 'Nutrição', 'areas': {'dieta', 'clinico'}},
    'treino':   {'nome': 'Treino',   'areas': {'treino', 'clinico'}},
    'recepcao': {'nome': 'Recepção', 'areas': set()},
}


def init_tabelas(conn):
    for col in ("funcao TEXT DEFAULT 'completo'", "ve_todos INTEGER DEFAULT 0"):
        try: conn.execute(f"ALTER TABLE usuarios ADD COLUMN {col}")
        except Exception: pass
    conn.execute("""CREATE TABLE IF NOT EXISTS aluno_responsaveis (
        aluno_id INTEGER NOT NULL, usuario_id INTEGER NOT NULL, PRIMARY KEY (aluno_id, usuario_id))""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_resp_usuario ON aluno_responsaveis(usuario_id)")
    conn.execute("CREATE TABLE IF NOT EXISTS migracoes (nome TEXT PRIMARY KEY, aplicada_em TEXT)")
    if not conn.execute("SELECT 1 FROM migracoes WHERE nome = 'equipe_responsaveis'").fetchone():
        # Quem já estava na equipe via todos os alunos: continua vendo, para ninguém perder acesso de surpresa
        conn.execute("UPDATE usuarios SET funcao = 'completo', ve_todos = 1 WHERE role = 'funcionario'")
        # Aluno cadastrado por um membro da equipe fica com ele como responsável
        conn.execute("""INSERT OR IGNORE INTO aluno_responsaveis (aluno_id, usuario_id)
                        SELECT a.id, a.created_by FROM alunos a JOIN usuarios u ON u.id = a.created_by
                        WHERE u.role = 'funcionario' AND u.owner_id = a.org_id""")
        conn.execute("INSERT INTO migracoes (nome, aplicada_em) VALUES ('equipe_responsaveis', datetime('now'))")


def contexto(conn):
    """Dados de acesso de quem está logado, ou None se não for profissional."""
    role, uid = session.get('role'), session.get('user_id')
    if role in ('organizacao', 'comum'):
        return {'uid': uid, 'org_id': uid, 'dono': True, 'funcao': 'completo', 've_todos': True}
    if role == 'funcionario':
        u = conn.execute("SELECT owner_id, funcao, ve_todos FROM usuarios WHERE id = ? AND role = 'funcionario'", (uid,)).fetchone()
        if not u or not u['owner_id']:
            return None
        funcao = u['funcao'] if u['funcao'] in FUNCOES else 'completo'
        return {'uid': uid, 'org_id': u['owner_id'], 'dono': False, 'funcao': funcao,
                've_todos': bool(u['ve_todos']) or funcao == 'recepcao'}
    return None


def pode_area(ctx, area):
    return bool(ctx) and (area is None or area in FUNCOES[ctx['funcao']]['areas'])


def filtro_alunos(ctx, alias='a'):
    """Trecho de WHERE com os alunos que essa pessoa enxerga."""
    sql, params = f"{alias}.org_id = ?", [ctx['org_id']]
    if not ctx['ve_todos']:
        sql += f" AND {alias}.id IN (SELECT aluno_id FROM aluno_responsaveis WHERE usuario_id = ?)"
        params.append(ctx['uid'])
    return sql, params


def pode_aluno(conn, aluno_id, area=None, ctx=None):
    ctx = ctx or contexto(conn)
    if not ctx or not pode_area(ctx, area):
        return False
    try:
        aluno_id = int(aluno_id)
    except (TypeError, ValueError):
        return False
    sql, params = filtro_alunos(ctx)
    return conn.execute(f"SELECT 1 FROM alunos a WHERE a.id = ? AND {sql}", [aluno_id] + params).fetchone() is not None
