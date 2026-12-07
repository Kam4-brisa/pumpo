"""Assinaturas pelo Asaas.

Fluxo: o profissional escolhe o plano em /assinatura -> criamos cliente + assinatura no Asaas
-> ele paga na página do próprio Asaas (Pix, boleto ou cartão; o cartão nunca passa pelo Pumpo)
-> o Asaas chama /webhook/asaas -> conferimos o pagamento direto na API e liberamos o plano.

Segurança:
- Preço e limite de alunos saem de PLANOS (servidor). O navegador só manda o id do plano.
- O webhook exige o token configurado no Asaas e, mesmo assim, o pagamento é consultado
  de novo na API antes de liberar qualquer coisa. Cada pagamento é processado uma vez só.
- Só o dono da conta (comum/organizacao) assina. Funcionário não.

Ambiente: ASAAS_API_KEY, ASAAS_AMBIENTE (sandbox|producao), ASAAS_WEBHOOK_TOKEN.
"""
import hmac
import os
import re
import time
from datetime import datetime, timedelta

import requests
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

from db import get_db, plano_efetivo
from rotas.cupons import cupom_ativo, preco_com_cupom

pagamento_bp = Blueprint('pagamento', __name__)

# Preço e limite de alunos. "Sob medida" é negociado e liberado pelo admin.
# Desconto só existe via cupom de parceiro (rotas/cupons.py), nos primeiros meses definidos no cupom.
PLANOS = {
    'essencial':   {'nome': 'Essencial',   'valor': 59.0,  'alunos': 10},
    'iniciante':   {'nome': 'Iniciante',   'valor': 100.0, 'alunos': 20},
    'consolidado': {'nome': 'Consolidado', 'valor': 200.0, 'alunos': 40},
    'premium':     {'nome': 'Premium',     'valor': 400.0, 'alunos': 80},
}
MESES_PROMO_ANTIGA = 3  # assinaturas criadas antes dos cupons, com 50% nos 3 primeiros meses
DIAS_TOLERANCIA = 3  # dias depois do vencimento em que o plano segue ativo esperando o pagamento
TERMOS_VERSAO = '2026-09-24'


def asaas_ativo():
    return bool(os.environ.get('ASAAS_API_KEY'))


def _base():
    if os.environ.get('ASAAS_AMBIENTE', 'sandbox') == 'producao':
        return 'https://api.asaas.com/v3'
    return 'https://api-sandbox.asaas.com/v3'


class ErroAsaas(Exception):
    pass


def asaas(metodo, caminho, **kwargs):
    try:
        r = requests.request(metodo, _base() + caminho, timeout=15, headers={
            'access_token': os.environ['ASAAS_API_KEY'], 'Content-Type': 'application/json',
            'User-Agent': 'Pumpo',
        }, **kwargs)
    except requests.RequestException:
        raise ErroAsaas('O sistema de pagamento não respondeu. Tente de novo em instantes.')
    if r.status_code >= 400:
        try:
            msg = r.json()['errors'][0]['description']
        except Exception:
            msg = 'Não foi possível falar com o sistema de pagamento.'
        raise ErroAsaas(msg)
    return r.json() if r.content else {}


def init_tabelas(conn):
    for col in ('plano_id TEXT', 'asaas_customer_id TEXT', 'asaas_subscription_id TEXT',
                'termos_aceitos_em TEXT', 'termos_versao TEXT'):
        try: conn.execute(f"ALTER TABLE usuarios ADD COLUMN {col}")
        except Exception: pass
    conn.execute("""CREATE TABLE IF NOT EXISTS assinaturas (
        id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, plano_id TEXT NOT NULL, valor REAL NOT NULL,
        promo INTEGER DEFAULT 0, pagamentos INTEGER DEFAULT 0, status TEXT DEFAULT 'pendente', criada_em TEXT)""")
    conn.execute("CREATE TABLE IF NOT EXISTS pagamentos_processados (id TEXT PRIMARY KEY, recebido_em TEXT)")


# ---------- validação de CPF/CNPJ ----------
def _dv(nums, pesos):
    s = sum(int(n) * p for n, p in zip(nums, pesos)) % 11
    return '0' if s < 2 else str(11 - s)

def documento_valido(doc):
    if len(doc) == 11 and len(set(doc)) > 1:
        return doc[9] == _dv(doc[:9], range(10, 1, -1)) and doc[10] == _dv(doc[:10], range(11, 1, -1))
    if len(doc) == 14 and len(set(doc)) > 1:
        p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        return doc[12] == _dv(doc[:12], p1) and doc[13] == _dv(doc[:13], [6] + p1)
    return False


def _cupom_da_conta(conn, uid):
    """Cupom que ainda dá desconto: a conta tem cupom ativo e nunca pagou uma assinatura."""
    user = conn.execute("SELECT cupom FROM usuarios WHERE id = ?", (uid,)).fetchone()
    if not user or not user['cupom']: return None
    if conn.execute("SELECT 1 FROM assinaturas WHERE user_id = ? AND pagamentos > 0", (uid,)).fetchone(): return None
    cupom = cupom_ativo(conn, user['cupom'])
    return cupom if cupom and cupom['desconto'] > 0 and cupom['meses'] > 0 else None


def _dono_logado():
    """Id da conta que pode assinar, ou None (visitante, funcionário, admin)."""
    if session.get('role') in ('comum', 'organizacao'):
        return session.get('user_id')
    return None


# ---------- páginas ----------
@pagamento_bp.route('/assinatura')
def pagina_assinatura():
    plano = request.args.get('plano', '')
    if 'user_id' not in session:
        # depois de entrar/criar conta, volta direto para cá
        session['depois_login'] = '/assinatura' + (f'?plano={plano}' if plano in PLANOS else '')
        return redirect(url_for('cadastro'))
    if not _dono_logado():
        return redirect(url_for('org_panel'))
    conn = get_db()
    user = conn.execute("SELECT plano, plano_id, vencimento, limite_alunos, asaas_subscription_id, cupom FROM usuarios WHERE id = ?",
                        (session['user_id'],)).fetchone()
    ja_teve = conn.execute("SELECT 1 FROM assinaturas WHERE user_id = ? AND pagamentos > 0", (session['user_id'],)).fetchone()
    cupom = _cupom_da_conta(conn, session['user_id'])
    conn.close()
    precos = {pid: preco_com_cupom(pl['valor'], cupom) if cupom else pl['valor'] for pid, pl in PLANOS.items()}
    ativo = plano_efetivo(user['plano'], user['vencimento']) == 'pago'
    return render_template('assinatura.html', planos=PLANOS, plano_escolhido=plano if plano in PLANOS else '',
                           plano_atual=user["plano_id"] if ativo else None, assinante=ativo,
                           vencimento=user['vencimento'], tem_assinatura=bool(user['asaas_subscription_id']),
                           cupom=cupom, precos=precos, pode_cupom=not ja_teve and not user['cupom'],
                           pagamento_ativo=asaas_ativo())


_tentativas_cupom = {}

@pagamento_bp.route('/api/assinatura/cupom', methods=['POST'])
def aplicar_cupom():
    """Profissional que não veio pelo link do parceiro digita o cupom antes do primeiro pagamento."""
    uid = _dono_logado()
    if not uid: return jsonify({"status": "erro", "msg": "Entre na sua conta."}), 403
    conn = get_db()
    try:
        user = conn.execute("SELECT cupom FROM usuarios WHERE id = ?", (uid,)).fetchone()
        if user['cupom']:
            return jsonify({"status": "erro", "msg": "Sua conta já tem um cupom."}), 400
        if conn.execute("SELECT 1 FROM assinaturas WHERE user_id = ? AND pagamentos > 0", (uid,)).fetchone():
            return jsonify({"status": "erro", "msg": "O cupom vale só para a primeira assinatura."}), 400
        agora = time.time()
        recentes = [t for t in _tentativas_cupom.get(uid, []) if agora - t < 3600]
        if len(recentes) >= 10:
            return jsonify({"status": "erro", "msg": "Muitas tentativas. Tente de novo mais tarde."}), 429
        _tentativas_cupom[uid] = recentes + [agora]
        cupom = cupom_ativo(conn, (request.get_json(silent=True) or {}).get('codigo'))
        if not cupom:
            return jsonify({"status": "erro", "msg": "Cupom inválido ou encerrado."}), 400
        conn.execute("UPDATE usuarios SET cupom = ? WHERE id = ?", (cupom['codigo'], uid))
        conn.commit()
        return jsonify({"status": "sucesso"})
    finally:
        conn.close()


_checkouts = {}

@pagamento_bp.route('/api/assinatura/checkout', methods=['POST'])
def checkout():
    uid = _dono_logado()
    if not uid: return jsonify({"status": "erro", "msg": "Entre na sua conta para assinar."}), 403
    if not asaas_ativo(): return jsonify({"status": "erro", "msg": "Pagamento indisponível no momento."}), 503

    agora = time.time()
    recentes = [t for t in _checkouts.get(uid, []) if agora - t < 3600]
    if len(recentes) >= 6:
        return jsonify({"status": "erro", "msg": "Muitas tentativas. Tente de novo mais tarde."}), 429
    _checkouts[uid] = recentes + [agora]

    data = request.get_json(silent=True) or {}
    plano_id = data.get('plano')
    doc = re.sub(r'\D', '', data.get('documento') or '')
    erros = {}
    if plano_id not in PLANOS: erros['plano'] = "Escolha um plano."
    if not documento_valido(doc): erros['documento'] = "CPF ou CNPJ inválido."
    if data.get('aceite') is not True: erros['aceite'] = "Você precisa concordar com a cobrança recorrente e os termos."
    if erros: return jsonify({"status": "erro", "erros": erros}), 400

    plano = PLANOS[plano_id]
    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()
        if plano_efetivo(user['plano'], user['vencimento']) == 'pago' and user['plano_id'] == plano_id and user['asaas_subscription_id']:
            return jsonify({"status": "erro", "msg": "Você já está nesse plano."}), 400

        # Assinatura criada antes e ainda não paga: cancela para não gerar cobrança dupla
        for pend in conn.execute("SELECT id FROM assinaturas WHERE user_id = ? AND status = 'pendente'", (uid,)).fetchall():
            try: asaas('DELETE', f"/subscriptions/{pend['id']}")
            except ErroAsaas: pass
            conn.execute("UPDATE assinaturas SET status = 'cancelada' WHERE id = ?", (pend['id'],))
        conn.commit()

        cliente = user['asaas_customer_id']
        if cliente:
            asaas('POST', f"/customers/{cliente}", json={'cpfCnpj': doc})
        else:
            cliente = asaas('POST', '/customers', json={
                'name': user['nome_completo'] or user['username'], 'cpfCnpj': doc,
                'email': user['email'] or None, 'externalReference': str(uid),
                'notificationDisabled': False,
            })['id']
            conn.execute("UPDATE usuarios SET asaas_customer_id = ? WHERE id = ?", (cliente, uid))
            conn.commit()

        cupom = _cupom_da_conta(conn, uid)
        valor = preco_com_cupom(plano['valor'], cupom) if cupom else plano['valor']
        assinatura = asaas('POST', '/subscriptions', json={
            'customer': cliente, 'billingType': 'UNDEFINED',  # cliente escolhe Pix, boleto ou cartão
            'value': valor, 'nextDueDate': datetime.now().strftime('%Y-%m-%d'), 'cycle': 'MONTHLY',
            'description': f"Pumpo - Plano {plano['nome']}", 'externalReference': f"{uid}:{plano_id}",
        })
        conn.execute("INSERT INTO assinaturas (id, user_id, plano_id, valor, promo, meses_promo, criada_em) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (assinatura['id'], uid, plano_id, valor, 1 if cupom else 0, cupom['meses'] if cupom else 0,
                      datetime.now().isoformat(timespec='seconds')))
        conn.execute("UPDATE usuarios SET termos_aceitos_em = COALESCE(termos_aceitos_em, ?), termos_versao = ? WHERE id = ?",
                     (datetime.now().isoformat(timespec='seconds'), TERMOS_VERSAO, uid))
        conn.commit()

        cobrancas = asaas('GET', '/payments', params={'subscription': assinatura['id']}).get('data') or []
        if not cobrancas:
            return jsonify({"status": "erro", "msg": "Assinatura criada, mas a cobrança ainda não saiu. Atualize a página em instantes."}), 502
        return jsonify({"status": "sucesso", "url": cobrancas[0]['invoiceUrl']})
    except ErroAsaas as e:
        return jsonify({"status": "erro", "msg": str(e)}), 502
    finally:
        conn.close()


@pagamento_bp.route('/api/assinatura/cancelar', methods=['POST'])
def cancelar():
    uid = _dono_logado()
    if not uid: return jsonify({"status": "erro", "msg": "Negado."}), 403
    conn = get_db()
    user = conn.execute("SELECT asaas_subscription_id, vencimento FROM usuarios WHERE id = ?", (uid,)).fetchone()
    if not user['asaas_subscription_id']:
        conn.close()
        return jsonify({"status": "erro", "msg": "Você não tem assinatura ativa."}), 400
    try:
        asaas('DELETE', f"/subscriptions/{user['asaas_subscription_id']}")
    except ErroAsaas as e:
        conn.close()
        return jsonify({"status": "erro", "msg": str(e)}), 502
    conn.execute("UPDATE assinaturas SET status = 'cancelada' WHERE id = ?", (user['asaas_subscription_id'],))
    conn.execute("UPDATE usuarios SET asaas_subscription_id = NULL WHERE id = ?", (uid,))
    conn.commit()
    conn.close()
    # o plano segue valendo até o fim do período já pago
    return jsonify({"status": "sucesso", "ate": user['vencimento']})


# ---------- webhook ----------
@pagamento_bp.route('/webhook/asaas', methods=['POST'])
def webhook_asaas():
    esperado = os.environ.get('ASAAS_WEBHOOK_TOKEN', '')
    recebido = request.headers.get('asaas-access-token', '')
    if not esperado or not hmac.compare_digest(esperado, recebido):
        return jsonify({"erro": "não autorizado"}), 401

    evento = request.get_json(silent=True) or {}
    tipo = evento.get('event', '')
    pay_id = (evento.get('payment') or {}).get('id')
    if not pay_id or not tipo.startswith('PAYMENT_'):
        return jsonify({"ok": True})  # evento que não usamos

    try:
        pagamento = asaas('GET', f"/payments/{pay_id}")  # não confia no corpo do webhook
    except ErroAsaas:
        return jsonify({"erro": "tentar de novo"}), 503  # o Asaas reenvia

    conn = get_db()
    try:
        ass = conn.execute("SELECT * FROM assinaturas WHERE id = ?", (pagamento.get('subscription'),)).fetchone()
        if not ass:
            return jsonify({"ok": True})  # cobrança que não é de assinatura do Pumpo

        if pagamento.get('status') in ('CONFIRMED', 'RECEIVED', 'RECEIVED_IN_CASH'):
            if conn.execute("SELECT 1 FROM pagamentos_processados WHERE id = ?", (pay_id,)).fetchone():
                return jsonify({"ok": True})
            if float(pagamento.get('value') or 0) + 0.01 < ass['valor']:
                return jsonify({"ok": True})  # valor menor que o do plano: não libera
            try:
                _ativar(conn, ass)
            except ErroAsaas:
                conn.rollback()
                return jsonify({"erro": "tentar de novo"}), 503
            dono = conn.execute("SELECT cupom FROM usuarios WHERE id = ?", (ass['user_id'],)).fetchone()
            conn.execute("INSERT INTO pagamentos_processados (id, recebido_em, user_id, valor, cupom) VALUES (?, ?, ?, ?, ?)",
                         (pay_id, datetime.now().isoformat(timespec='seconds'), ass['user_id'],
                          float(pagamento.get('value') or 0), dono['cupom'] if dono else None))
            conn.commit()
        elif pagamento.get('status') in ('REFUNDED', 'REFUND_REQUESTED', 'CHARGEBACK_REQUESTED', 'CHARGEBACK_DISPUTE'):
            ontem = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            conn.execute("UPDATE usuarios SET vencimento = ? WHERE id = ? AND asaas_subscription_id = ?",
                         (ontem, ass['user_id'], ass['id']))
            conn.execute("UPDATE pagamentos_processados SET valor = 0 WHERE id = ?", (pay_id,))  # estorno não gera comissão
            conn.commit()
        return jsonify({"ok": True})
    finally:
        conn.close()


def _ativar(conn, ass):
    plano = PLANOS[ass['plano_id']]
    user = conn.execute("SELECT asaas_subscription_id FROM usuarios WHERE id = ?", (ass['user_id'],)).fetchone()

    # Troca de plano: a assinatura antiga só é cancelada quando a nova é paga
    antiga = user['asaas_subscription_id']
    if antiga and antiga != ass['id']:
        try: asaas('DELETE', f"/subscriptions/{antiga}")
        except ErroAsaas: pass
        conn.execute("UPDATE assinaturas SET status = 'cancelada' WHERE id = ?", (antiga,))

    pagos = ass['pagamentos'] + 1
    conn.execute("UPDATE assinaturas SET pagamentos = ?, status = 'ativa' WHERE id = ?", (pagos, ass['id']))

    assinatura = asaas('GET', f"/subscriptions/{ass['id']}")
    # Fim do desconto do cupom: depois dos meses combinados vale o preço cheio
    meses = ass['meses_promo'] if ass['meses_promo'] is not None else MESES_PROMO_ANTIGA
    if ass['promo'] and pagos >= meses and ass['valor'] < plano['valor']:
        asaas('POST', f"/subscriptions/{ass['id']}", json={'value': plano['valor'], 'updatePendingPayments': True})
        conn.execute("UPDATE assinaturas SET valor = ? WHERE id = ?", (plano['valor'], ass['id']))

    proxima = assinatura.get('nextDueDate') or (datetime.now() + timedelta(days=31)).strftime('%Y-%m-%d')
    vencimento = (datetime.strptime(proxima, '%Y-%m-%d') + timedelta(days=DIAS_TOLERANCIA)).strftime('%Y-%m-%d')
    conn.execute("""UPDATE usuarios SET plano = 'pago', plano_id = ?, limite_alunos = ?, vencimento = ?, asaas_subscription_id = ?
                    WHERE id = ?""", (ass['plano_id'], plano['alunos'], vencimento, ass['id'], ass['user_id']))
