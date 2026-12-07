"""Limite de requisições por IP e bloqueio temporário.

Os contadores ficam em memória (cada worker conta os seus); o bloqueio fica no banco,
para valer em todos os workers e sobreviver a um restart."""
import threading
import time
from datetime import datetime, timedelta

from flask import jsonify, request

from db import get_db

# regra: (máximo de eventos, janela em segundos, minutos de bloqueio ao estourar)
REGRAS = {
    'login_falha':   (10, 15 * 60, 15),   # senha errada
    'login_conta':   (8, 15 * 60, 15),    # senha errada na mesma conta, de qualquer IP (a chave é 'conta:<login>')
    'token_invalido': (20, 10 * 60, 60),  # link de aluno inexistente: alguém tentando adivinhar
    'publica':       (90, 60, 10),        # rotas do app do aluno
    'api':           (300, 60, 5),        # resto da API
    'cadastro':      (5, 60 * 60, 60),
    'esqueci':       (5, 60 * 60, 60),    # pedidos de redefinir senha
}

_eventos = {}
_trava = threading.Lock()
_cache_bloqueio = {}  # ip -> (até quando, checado em), evita ir ao banco a cada requisição


def init_tabelas(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS ip_bloqueios (
        ip TEXT PRIMARY KEY, ate TEXT NOT NULL, motivo TEXT, criado_em TEXT)""")


def ip_atual():
    return request.remote_addr or '?'


def bloqueado_ate(ip):
    agora = time.time()
    cache = _cache_bloqueio.get(ip)
    if cache and agora - cache[1] < 10:
        return cache[0] if cache[0] > agora else None
    conn = get_db()
    row = conn.execute("SELECT ate FROM ip_bloqueios WHERE ip = ?", (ip,)).fetchone()
    conn.close()
    ate = datetime.fromisoformat(row['ate']).timestamp() if row else 0
    _cache_bloqueio[ip] = (ate, agora)
    return ate if ate > agora else None


def bloquear(ip, minutos, motivo):
    ate = datetime.now() + timedelta(minutes=minutos)
    conn = get_db()
    conn.execute("""INSERT INTO ip_bloqueios (ip, ate, motivo, criado_em) VALUES (?, ?, ?, ?)
                    ON CONFLICT(ip) DO UPDATE SET ate = excluded.ate, motivo = excluded.motivo, criado_em = excluded.criado_em""",
                 (ip, ate.isoformat(timespec='seconds'), motivo, datetime.now().isoformat(timespec='seconds')))
    conn.execute("DELETE FROM ip_bloqueios WHERE ate < ?", (datetime.now().isoformat(timespec='seconds'),))
    conn.commit()
    conn.close()
    _cache_bloqueio[ip] = (ate.timestamp(), time.time())


def registrar(tipo, ip=None):
    """Conta um evento; se passar do limite da regra, bloqueia o IP. Devolve True se bloqueou."""
    ip = ip or ip_atual()
    maximo, janela, minutos = REGRAS[tipo]
    agora = time.time()
    with _trava:
        lista = [t for t in _eventos.get((tipo, ip), []) if agora - t < janela]
        lista.append(agora)
        _eventos[(tipo, ip)] = lista
        estourou = len(lista) > maximo
        if estourou:
            _eventos.pop((tipo, ip), None)
        if len(_eventos) > 50000:  # limpeza de chaves velhas
            for k in [k for k, v in _eventos.items() if not v or agora - v[-1] > 3600]:
                _eventos.pop(k, None)
    if estourou:
        bloquear(ip, minutos, tipo)
    return estourou


def resposta_bloqueio(ate):
    minutos = max(1, round((ate - time.time()) / 60))
    msg = f"Muitas tentativas. Tente de novo em {minutos} min."
    if request.path.startswith('/api/') or request.is_json:
        resp = jsonify({"erro": msg, "status": "erro", "msg": msg})
    else:
        resp = msg
    return resp, 429, {"Retry-After": str(minutos * 60)}


def antes_da_requisicao():
    """Registrar em app.before_request. Recusa IPs bloqueados e conta o uso da API."""
    if request.endpoint == 'static' or request.path == '/webhook/asaas':
        return
    ip = ip_atual()
    ate = bloqueado_ate(ip)
    if ate:
        return resposta_bloqueio(ate)
    if request.path.startswith('/api/public/'):
        tipo = 'publica'
    elif request.path.startswith('/api/'):
        tipo = 'api'
    else:
        return
    if registrar(tipo, ip):
        return resposta_bloqueio(bloqueado_ate(ip))


def depois_da_requisicao(resp):
    """Registrar em app.after_request. Link de aluno inexistente conta como tentativa de adivinhar token."""
    if resp.status_code == 404 and (request.path.startswith('/aluno/') or request.path.startswith('/api/public/')):
        registrar('token_invalido')
    return resp
