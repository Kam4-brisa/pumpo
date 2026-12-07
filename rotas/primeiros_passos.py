"""Checklist de primeiros passos do profissional: calculado pelos dados da conta, não por cliques."""
from flask import Blueprint, jsonify

from db import get_db, NOME_ALUNO_DEMO
from rotas.acesso import contexto

passos_bp = Blueprint('primeiros_passos', __name__)

NOME_DEMO = NOME_ALUNO_DEMO


@passos_bp.route('/api/org/primeiros_passos')
def primeiros_passos():
    conn = get_db()
    ctx = contexto(conn)
    if not ctx or not ctx['dono']:
        conn.close()
        return jsonify({"mostrar": False})
    org = ctx['org_id']
    reais = conn.execute("SELECT id, nome FROM alunos WHERE org_id = ? AND nome != ? ORDER BY id", (org, NOME_DEMO)).fetchall()
    ids = [a['id'] for a in reais]
    marcas = ','.join('?' * len(ids))

    def algum(sql):
        return bool(ids) and conn.execute(sql.format(m=marcas), ids).fetchone() is not None

    com_plano = algum("SELECT 1 FROM dietas WHERE aluno_id IN ({m})") or algum("SELECT 1 FROM treinos WHERE aluno_id IN ({m})")
    enviado = algum("SELECT 1 FROM alunos WHERE id IN ({m}) AND codigo_acesso IS NOT NULL")
    entrou = algum("SELECT 1 FROM aluno_sessoes WHERE aluno_id IN ({m})") or algum(
        "SELECT 1 FROM treinos_concluidos WHERE aluno_id IN ({m})")
    logo = conn.execute("SELECT logo FROM usuarios WHERE id = ?", (org,)).fetchone()
    conn.close()
    primeiro = ids[0] if ids else None
    # Os mesmos 3 passos da landing; o aluno entrar e a logo ficam fora da contagem
    passos = [
        {"id": "aluno", "feito": bool(ids)},
        {"id": "plano", "feito": com_plano, "aluno_id": primeiro},
        {"id": "enviar", "feito": enviado, "aluno_id": primeiro, "nome": reais[0]['nome'] if reais else ''},
    ]
    return jsonify({"mostrar": True, "passos": passos, "entrou": entrou, "marca": bool(logo and logo['logo'])})
