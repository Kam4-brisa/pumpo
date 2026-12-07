"""Cupons de parceiros (influenciadores e embaixadores).

Fluxo: o parceiro divulga pumpo.com.br/c/CODIGO -> o cupom fica guardado num cookie por 60 dias
-> a conta criada nesse período nasce ligada ao cupom (usuarios.cupom).
Quem não veio pelo link pode digitar o cupom na tela de assinatura, antes do primeiro pagamento.

O cupom dá desconto nos primeiros meses (definido por cupom) e registra a comissão do parceiro:
todo pagamento confirmado de uma conta com cupom entra em pagamentos_processados com valor e cupom,
e o admin vê quanto pagar a cada parceiro por mês.
"""
import re
from datetime import datetime

from flask import Blueprint, current_app, jsonify, redirect, request, session

from db import get_db

cupons_bp = Blueprint('cupons', __name__)

COOKIE = 'pumpo_cupom'
DIAS_COOKIE = 60


def init_tabelas(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS cupons (
        codigo TEXT PRIMARY KEY, parceiro TEXT NOT NULL, contato TEXT,
        desconto INTEGER NOT NULL DEFAULT 50, meses INTEGER NOT NULL DEFAULT 3,
        comissao INTEGER NOT NULL DEFAULT 30, ativo INTEGER DEFAULT 1, criado_em TEXT)""")
    for tabela, col in (('usuarios', 'cupom TEXT'), ('assinaturas', 'meses_promo INTEGER'),
                        ('pagamentos_processados', 'user_id INTEGER'), ('pagamentos_processados', 'valor REAL'),
                        ('pagamentos_processados', 'cupom TEXT')):
        try: conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {col}")
        except Exception: pass


def normalizar(codigo):
    return re.sub(r'[^A-Z0-9]', '', (codigo or '').upper())[:20]


def cupom_ativo(conn, codigo):
    codigo = normalizar(codigo)
    if len(codigo) < 3:
        return None
    return conn.execute("SELECT * FROM cupons WHERE codigo = ? AND ativo = 1", (codigo,)).fetchone()


def cupom_do_visitante(conn):
    """Cupom guardado pelo link do parceiro, se ainda estiver ativo."""
    return cupom_ativo(conn, request.cookies.get(COOKIE))


def preco_com_cupom(valor, cupom):
    return round(valor * (100 - cupom['desconto']) / 100, 2)


@cupons_bp.route('/c/<codigo>')
def link_parceiro(codigo):
    conn = get_db()
    cupom = cupom_ativo(conn, codigo)
    conn.close()
    resp = redirect('/#planos' if cupom else '/')
    if cupom:
        resp.set_cookie(COOKIE, cupom['codigo'], max_age=DIAS_COOKIE * 86400, samesite='Lax', httponly=True,
                        secure=current_app.config.get('SESSION_COOKIE_SECURE', True))
    return resp


# ---------- admin ----------
def _admin():
    return session.get('role') == 'admin'


def _int(v, minimo, maximo, padrao):
    try: return max(minimo, min(maximo, int(v)))
    except (TypeError, ValueError): return padrao


@cupons_bp.route('/api/admin/cupons', methods=['GET', 'POST'])
def admin_cupons():
    if not _admin(): return jsonify({"erro": "Acesso negado"}), 403
    conn = get_db()
    try:
        if request.method == 'POST':
            data = request.get_json(silent=True) or {}
            codigo = normalizar(data.get('codigo'))
            parceiro = (data.get('parceiro') or '').strip()[:80]
            if len(codigo) < 3: return jsonify({"erro": "O código precisa ter pelo menos 3 letras ou números."}), 400
            if not parceiro: return jsonify({"erro": "Informe o nome do parceiro."}), 400
            if conn.execute("SELECT 1 FROM cupons WHERE codigo = ?", (codigo,)).fetchone():
                return jsonify({"erro": "Já existe um cupom com esse código."}), 400
            conn.execute("""INSERT INTO cupons (codigo, parceiro, contato, desconto, meses, comissao, ativo, criado_em)
                            VALUES (?, ?, ?, ?, ?, ?, 1, ?)""",
                         (codigo, parceiro, (data.get('contato') or '').strip()[:120],
                          _int(data.get('desconto'), 0, 90, 50), _int(data.get('meses'), 0, 24, 3),
                          _int(data.get('comissao'), 0, 100, 30), datetime.now().isoformat(timespec='seconds')))
            conn.commit()
            return jsonify({"status": "sucesso"})

        mes = request.args.get('mes') or datetime.now().strftime('%Y-%m')
        if not re.fullmatch(r'\d{4}-\d{2}', mes): mes = datetime.now().strftime('%Y-%m')
        hoje = datetime.now().strftime('%Y-%m-%d')
        lista = []
        for c in conn.execute("SELECT * FROM cupons ORDER BY ativo DESC, criado_em DESC").fetchall():
            item = dict(c)
            item['cadastros'] = conn.execute("SELECT COUNT(*) FROM usuarios WHERE cupom = ?", (c['codigo'],)).fetchone()[0]
            item['assinantes'] = conn.execute(
                "SELECT COUNT(*) FROM usuarios WHERE cupom = ? AND plano = 'pago' AND vencimento >= ?",
                (c['codigo'], hoje)).fetchone()[0]
            recebido = conn.execute(
                "SELECT COALESCE(SUM(valor), 0) FROM pagamentos_processados WHERE cupom = ? AND substr(recebido_em, 1, 7) = ?",
                (c['codigo'], mes)).fetchone()[0]
            item['recebido_mes'] = round(recebido, 2)
            item['comissao_mes'] = round(recebido * c['comissao'] / 100, 2)
            lista.append(item)
        return jsonify({"mes": mes, "cupons": lista})
    finally:
        conn.close()


@cupons_bp.route('/api/admin/cupons/<codigo>', methods=['PUT'])
def admin_alternar_cupom(codigo):
    if not _admin(): return jsonify({"erro": "Acesso negado"}), 403
    conn = get_db()
    conn.execute("UPDATE cupons SET ativo = 1 - ativo WHERE codigo = ?", (normalizar(codigo),))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})
