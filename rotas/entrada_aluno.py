"""Acesso do aluno por código: o profissional envia um código, o aluno digita uma vez e o aparelho fica logado.

Vale igual para o navegador e para o app instalado (o app abre essas mesmas páginas).
Gerar um acesso novo troca o código, derruba os aparelhos logados e invalida o link antigo (/aluno/<token>)."""
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, make_response, redirect, render_template, request, current_app

import limite
from db import get_db
from rotas.acesso import contexto, pode_aluno

entrada_bp = Blueprint('entrada_aluno', __name__)

COOKIE = 'pumpo_aluno'
DURACAO = timedelta(days=365)
# sem letras e números que se confundem (0/O, 1/I/L)
ALFABETO = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'


def init_tabelas(conn):
    try:
        conn.execute("ALTER TABLE alunos ADD COLUMN codigo_acesso TEXT")
    except Exception:
        pass
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_alunos_codigo ON alunos(codigo_acesso)")
    conn.execute("""CREATE TABLE IF NOT EXISTS aluno_sessoes (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER NOT NULL,
                    hash TEXT UNIQUE NOT NULL, criado_em TEXT, usado_em TEXT, aparelho TEXT)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sessoes_aluno ON aluno_sessoes(aluno_id)")


def _hash(valor):
    return hashlib.sha256(valor.encode()).hexdigest()


def normalizar(codigo):
    return ''.join(c for c in str(codigo or '').upper() if c in ALFABETO)


def formatar(codigo):
    return f'{codigo[:4]}-{codigo[4:]}'


def _novo_codigo(conn):
    while True:
        c = ''.join(secrets.choice(ALFABETO) for _ in range(8))
        if not conn.execute("SELECT 1 FROM alunos WHERE codigo_acesso = ?", (c,)).fetchone():
            return c


def aluno_da_sessao(conn):
    """Aluno logado neste aparelho (pelo cookie), ou None."""
    valor = request.cookies.get(COOKIE)
    if not valor:
        return None
    s = conn.execute("""SELECT s.id, a.id aluno_id, a.nome, a.token_compartilhamento FROM aluno_sessoes s
                        JOIN alunos a ON a.id = s.aluno_id WHERE s.hash = ?""", (_hash(valor),)).fetchone()
    if s and not s['token_compartilhamento']:  # aluno antigo sem token: cria para o app funcionar
        conn.execute("UPDATE alunos SET token_compartilhamento = ? WHERE id = ?", (str(uuid.uuid4()), s['aluno_id']))
        conn.commit()
        return aluno_da_sessao(conn)
    if s:
        conn.execute("UPDATE aluno_sessoes SET usado_em = ? WHERE id = ?", (datetime.now().isoformat(timespec='seconds'), s['id']))
        conn.commit()
    return s


# ---------- profissional ----------

@entrada_bp.route('/api/org/acesso_aluno/<int:aluno_id>', methods=['POST'])
def acesso_aluno(aluno_id):
    """Devolve o código do aluno (cria se não tiver). Com {"novo": true}, gera outro e derruba os acessos antigos."""
    conn = get_db()
    ctx = contexto(conn)
    if not ctx or not pode_aluno(conn, aluno_id, ctx=ctx):
        conn.close()
        return jsonify({"erro": "Aluno não encontrado."}), 404
    novo = bool((request.get_json(silent=True) or {}).get('novo'))
    a = conn.execute("SELECT codigo_acesso, token_compartilhamento FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    codigo = a['codigo_acesso']
    if novo or not codigo:
        codigo = _novo_codigo(conn)
        token = a['token_compartilhamento'] or str(uuid.uuid4())
        if novo:
            token = str(uuid.uuid4())  # link antigo para de funcionar
            conn.execute("DELETE FROM aluno_sessoes WHERE aluno_id = ?", (aluno_id,))
        conn.execute("UPDATE alunos SET codigo_acesso = ?, token_compartilhamento = ? WHERE id = ?", (codigo, token, aluno_id))
        conn.commit()
    aparelhos = conn.execute("SELECT COUNT(*) FROM aluno_sessoes WHERE aluno_id = ?", (aluno_id,)).fetchone()[0]
    conn.close()
    return jsonify({"codigo": formatar(codigo), "link": request.host_url + 'entrar?c=' + codigo, "aparelhos": aparelhos})


# ---------- aluno ----------

@entrada_bp.route('/entrar')
def pagina_entrar():
    conn = get_db()
    logado = aluno_da_sessao(conn)
    conn.close()
    if logado and not request.args.get('c'):
        return redirect('/meu')
    return render_template('entrar_aluno.html', codigo=formatar(normalizar(request.args.get('c')))
                           if len(normalizar(request.args.get('c'))) == 8 else '')


@entrada_bp.route('/api/public/entrar', methods=['POST'])
def entrar():
    codigo = normalizar((request.get_json(silent=True) or {}).get('codigo'))
    conn = get_db()
    a = conn.execute("SELECT id FROM alunos WHERE codigo_acesso = ?", (codigo,)).fetchone() if len(codigo) == 8 else None
    if not a:
        conn.close()
        if limite.registrar('login_falha'):
            return limite.resposta_bloqueio(limite.bloqueado_ate(limite.ip_atual()))
        return jsonify({"erro": "Código não encontrado. Confira com seu profissional."}), 400
    valor = secrets.token_urlsafe(32)
    agora = datetime.now().isoformat(timespec='seconds')
    conn.execute("INSERT INTO aluno_sessoes (aluno_id, hash, criado_em, usado_em, aparelho) VALUES (?, ?, ?, ?, ?)",
                 (a['id'], _hash(valor), agora, agora, (request.headers.get('User-Agent') or '')[:200]))
    conn.commit()
    conn.close()
    resp = make_response(jsonify({"ok": True, "destino": "/meu"}))
    resp.set_cookie(COOKIE, valor, max_age=int(DURACAO.total_seconds()), httponly=True, samesite='Lax',
                    secure=current_app.config.get('SESSION_COOKIE_SECURE', True))
    return resp


@entrada_bp.route('/meu')
def meu_app():
    conn = get_db()
    s = aluno_da_sessao(conn)
    conn.close()
    if not s:
        return redirect('/entrar')
    return render_template('view_aluno.html', nome_aluno=s['nome'], token=s['token_compartilhamento'], sessao=True)


@entrada_bp.route('/sair_aluno', methods=['POST'])
def sair_aluno():
    valor = request.cookies.get(COOKIE)
    if valor:
        conn = get_db()
        conn.execute("DELETE FROM aluno_sessoes WHERE hash = ?", (_hash(valor),))
        conn.commit()
        conn.close()
    resp = make_response(jsonify({"ok": True, "destino": "/entrar"}))
    resp.delete_cookie(COOKIE)
    return resp
