"""Mensalidades dos alunos: valor e dia de vencimento de cada um, quem pagou no mês, quem está atrasado
e a cobrança pelo WhatsApp com a chave Pix do profissional.

- mensalidade_planos: um por aluno (valor, dia de vencimento, ativo e o primeiro mês cobrado)
- mensalidade_pagamentos: um por aluno por mês ("competência" AAAA-MM). Ao marcar como pago, entra uma receita
  no Financeiro (org_financas); ao desfazer, a receita sai.
Só o dono da conta (personal autônomo ou dono da equipe) mexe em dinheiro, como no Financeiro.
"""
import calendar
import json
import re
from datetime import date, datetime

from flask import Blueprint, jsonify, request, session

from db import get_db

mensalidades_bp = Blueprint('mensalidades', __name__)
FORMAS = ('pix', 'dinheiro', 'cartao', 'transferencia', 'outro')


def init_tabelas(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS mensalidade_planos (
        aluno_id INTEGER PRIMARY KEY, org_id INTEGER NOT NULL, valor REAL NOT NULL, dia_vencimento INTEGER NOT NULL,
        ativo INTEGER DEFAULT 1, inicio TEXT NOT NULL, atualizado_em TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS mensalidade_pagamentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, org_id INTEGER NOT NULL, aluno_id INTEGER NOT NULL, competencia TEXT NOT NULL,
        valor REAL NOT NULL, pago_em TEXT NOT NULL, forma TEXT, lancamento_id INTEGER, criado_em TEXT,
        UNIQUE (aluno_id, competencia))""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mens_pag_org ON mensalidade_pagamentos(org_id, competencia)")
    conn.execute("CREATE TABLE IF NOT EXISTS org_config (org_id INTEGER PRIMARY KEY, chave_pix TEXT)")


def _dono():
    """id da conta dona (quem pode ver dinheiro) ou None."""
    return session.get('user_id') if session.get('role') in ('organizacao', 'comum') else None


def _mes(v):
    v = str(v or '')
    return v if re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', v) else date.today().strftime('%Y-%m')


def _num(v, minimo, maximo):
    try:
        x = float(str(v).replace(',', '.'))
    except (TypeError, ValueError):
        return None
    return x if minimo <= x <= maximo else None


def vencimento(mes, dia):
    """Data de vencimento no mês (dia 31 em fevereiro vira o último dia)."""
    a, m = map(int, mes.split('-'))
    return date(a, m, min(int(dia), calendar.monthrange(a, m)[1]))


def _meses_antes(mes, n):
    a, m = map(int, mes.split('-'))
    out = []
    for _ in range(n):
        out.append(f"{a:04d}-{m:02d}")
        m -= 1
        if not m:
            a, m = a - 1, 12
    return list(reversed(out))


def situacao_mes(conn, org_id, mes, hoje=None):
    """Cada aluno da conta com o plano e o status da mensalidade do mês."""
    from rotas.org import telefone_whatsapp
    hoje = hoje or date.today()
    alunos = conn.execute("SELECT id, nome, anamnese FROM alunos WHERE org_id = ? ORDER BY nome COLLATE NOCASE", (org_id,)).fetchall()
    planos = {r['aluno_id']: dict(r) for r in conn.execute("SELECT * FROM mensalidade_planos WHERE org_id = ?", (org_id,))}
    pagos = {r['aluno_id']: dict(r) for r in conn.execute(
        "SELECT aluno_id, valor, pago_em, forma FROM mensalidade_pagamentos WHERE org_id = ? AND competencia = ?", (org_id, mes))}
    lista = []
    for a in alunos:
        p, pg = planos.get(a['id']), pagos.get(a['id'])
        try:
            tel = telefone_whatsapp((json.loads(a['anamnese']) if a['anamnese'] else {}).get('telefone'))
        except (TypeError, ValueError, AttributeError):
            tel = ''
        item = {'id': a['id'], 'nome': a['nome'], 'whatsapp': tel, 'plano': None, 'pagamento': pg, 'vencimento': None, 'dias': None}
        if p:
            item['plano'] = {'valor': p['valor'], 'dia': p['dia_vencimento'], 'ativo': bool(p['ativo'])}
            venc = vencimento(mes, p['dia_vencimento'])
            item['vencimento'] = venc.isoformat()
        if pg:
            item['status'] = 'pago'
        elif not p:
            item['status'] = 'sem_plano'
        elif not p['ativo']:
            item['status'] = 'inativo'
        elif mes < p['inicio']:
            item['status'] = 'sem_cobranca'
        elif venc < hoje:
            item['status'], item['dias'] = 'atrasado', (hoje - venc).days
        else:
            item['status'], item['dias'] = 'a_vencer', (venc - hoje).days
        lista.append(item)
    cobraveis = [x for x in lista if x['status'] in ('pago', 'atrasado', 'a_vencer')]
    resumo = {
        'previsto': round(sum((x['pagamento'] or {}).get('valor') or x['plano']['valor'] for x in cobraveis if x['plano'] or x['pagamento']), 2),
        'recebido': round(sum(x['pagamento']['valor'] for x in lista if x['pagamento']), 2),
        'pagos': sum(1 for x in lista if x['status'] == 'pago'),
        'atrasados': sum(1 for x in lista if x['status'] == 'atrasado'),
        'valor_atrasado': round(sum(x['plano']['valor'] for x in lista if x['status'] == 'atrasado'), 2),
        'a_vencer': sum(1 for x in lista if x['status'] == 'a_vencer'),
        'valor_a_vencer': round(sum(x['plano']['valor'] for x in lista if x['status'] == 'a_vencer'), 2),
        'cobraveis': len(cobraveis), 'sem_plano': sum(1 for x in lista if x['status'] == 'sem_plano'),
    }
    return lista, resumo


@mensalidades_bp.route('/api/mensalidades')
def listar():
    org_id = _dono()
    if not org_id:
        return jsonify({'erro': 'Acesso negado.'}), 403
    mes = _mes(request.args.get('mes'))
    conn = get_db()
    try:
        lista, resumo = situacao_mes(conn, org_id, mes)
        # últimos 6 meses: previsto x recebido
        historico = []
        for m in _meses_antes(mes, 6):
            _, r = situacao_mes(conn, org_id, m)
            historico.append({'mes': m, 'previsto': r['previsto'], 'recebido': r['recebido']})
        cfg = conn.execute("SELECT chave_pix FROM org_config WHERE org_id = ?", (org_id,)).fetchone()
        return jsonify({'mes': mes, 'alunos': lista, 'resumo': resumo, 'historico': historico, 'chave_pix': cfg['chave_pix'] if cfg else ''})
    finally:
        conn.close()


def _aluno_da_conta(conn, org_id, aluno_id):
    try:
        return conn.execute("SELECT id, nome FROM alunos WHERE id = ? AND org_id = ?", (int(aluno_id), org_id)).fetchone()
    except (TypeError, ValueError):
        return None


@mensalidades_bp.route('/api/mensalidades/plano', methods=['POST'])
def salvar_plano():
    org_id = _dono()
    if not org_id:
        return jsonify({'erro': 'Acesso negado.'}), 403
    d = request.get_json(silent=True) or {}
    valor, dia = _num(d.get('valor'), 0.01, 100000), _num(d.get('dia'), 1, 31)
    if not valor or not dia:
        return jsonify({'erro': 'Informe o valor e o dia de vencimento (1 a 31).'}), 400
    conn = get_db()
    try:
        ids = d.get('alunos') or [d.get('aluno_id')]  # também aceita vários alunos de uma vez
        alunos = [a for a in (_aluno_da_conta(conn, org_id, i) for i in ids[:500]) if a]
        if not alunos:
            return jsonify({'erro': 'Aluno não encontrado.'}), 404
        agora = datetime.now().isoformat(timespec='seconds')
        for a in alunos:
            conn.execute("""INSERT INTO mensalidade_planos (aluno_id, org_id, valor, dia_vencimento, ativo, inicio, atualizado_em)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(aluno_id) DO UPDATE SET valor = excluded.valor, dia_vencimento = excluded.dia_vencimento,
                                ativo = excluded.ativo, atualizado_em = excluded.atualizado_em""",
                         (a['id'], org_id, round(valor, 2), int(dia), 0 if d.get('ativo') is False else 1, _mes(d.get('inicio')), agora))
        conn.commit()
        return jsonify({'status': 'sucesso', 'alunos': len(alunos)})
    finally:
        conn.close()


@mensalidades_bp.route('/api/mensalidades/pagar', methods=['POST'])
def pagar():
    """Registra o pagamento do mês e lança a receita no Financeiro."""
    org_id = _dono()
    if not org_id:
        return jsonify({'erro': 'Acesso negado.'}), 403
    d = request.get_json(silent=True) or {}
    mes = _mes(d.get('mes'))
    valor = _num(d.get('valor'), 0.01, 100000)
    dia = str(d.get('data') or '')
    dia = dia if re.fullmatch(r'\d{4}-\d{2}-\d{2}', dia) else date.today().isoformat()
    forma = d.get('forma') if d.get('forma') in FORMAS else 'pix'
    if not valor:
        return jsonify({'erro': 'Informe o valor recebido.'}), 400
    conn = get_db()
    try:
        a = _aluno_da_conta(conn, org_id, d.get('aluno_id'))
        if not a:
            return jsonify({'erro': 'Aluno não encontrado.'}), 404
        if conn.execute("SELECT 1 FROM mensalidade_pagamentos WHERE aluno_id = ? AND competencia = ?", (a['id'], mes)).fetchone():
            return jsonify({'erro': 'Este mês já está marcado como pago.'}), 400
        nome_mes = f"{mes[5:7]}/{mes[:4]}"
        lanc = conn.execute("INSERT INTO org_financas (owner_id, data, tipo, descricao, valor) VALUES (?, ?, 'receita', ?, ?)",
                            (org_id, dia, f"Mensalidade {a['nome']} ({nome_mes})", round(valor, 2))).lastrowid
        conn.execute("""INSERT INTO mensalidade_pagamentos (org_id, aluno_id, competencia, valor, pago_em, forma, lancamento_id, criado_em)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                     (org_id, a['id'], mes, round(valor, 2), dia, forma, lanc, datetime.now().isoformat(timespec='seconds')))
        conn.commit()
        return jsonify({'status': 'sucesso'})
    finally:
        conn.close()


@mensalidades_bp.route('/api/mensalidades/desfazer', methods=['POST'])
def desfazer():
    org_id = _dono()
    if not org_id:
        return jsonify({'erro': 'Acesso negado.'}), 403
    d = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        a = _aluno_da_conta(conn, org_id, d.get('aluno_id'))
        if not a:
            return jsonify({'erro': 'Aluno não encontrado.'}), 404
        pg = conn.execute("SELECT id, lancamento_id FROM mensalidade_pagamentos WHERE aluno_id = ? AND competencia = ?",
                          (a['id'], _mes(d.get('mes')))).fetchone()
        if pg:
            if pg['lancamento_id']:
                conn.execute("DELETE FROM org_financas WHERE id = ? AND owner_id = ?", (pg['lancamento_id'], org_id))
            conn.execute("DELETE FROM mensalidade_pagamentos WHERE id = ?", (pg['id'],))
            conn.commit()
        return jsonify({'status': 'sucesso'})
    finally:
        conn.close()


@mensalidades_bp.route('/api/mensalidades/config', methods=['POST'])
def salvar_config():
    org_id = _dono()
    if not org_id:
        return jsonify({'erro': 'Acesso negado.'}), 403
    chave = str((request.get_json(silent=True) or {}).get('chave_pix') or '').strip()[:120]
    conn = get_db()
    conn.execute("INSERT INTO org_config (org_id, chave_pix) VALUES (?, ?) ON CONFLICT(org_id) DO UPDATE SET chave_pix = excluded.chave_pix",
                 (org_id, chave))
    conn.commit()
    conn.close()
    return jsonify({'status': 'sucesso'})
