"""Defesas gerais do app: chave secreta, cabeçalhos de segurança e backup diário do banco.

- Chave secreta: vem de SECRET_KEY. Sem ela, gera uma aleatória e guarda ao lado do banco (nunca usa valor fixo,
  que deixaria qualquer um forjar a sessão de admin).
- Cabeçalhos: bloqueiam o site dentro de iframe de outro domínio (clickjacking), adivinhação de tipo de arquivo,
  vazamento do link do aluno (que leva o token) no Referer para outros sites, e forçam HTTPS no navegador.
- Backup: uma cópia por dia do SQLite em BACKUP_DIR (padrão: pasta "backups" ao lado do banco), guardando BACKUP_DIAS
  dias (padrão 7). Roda em segundo plano, puxado pelas próprias requisições, no máximo uma vez por dia em todos os workers.
  Protege contra apagar sem querer e banco corrompido.
- Backup fora do servidor (opcional): com BACKUP_S3_ENDPOINT, BACKUP_S3_BUCKET, BACKUP_S3_CHAVE e BACKUP_S3_SEGREDO,
  a cópia do dia também vai compactada para um bucket compatível com S3 (Cloudflare R2, Backblaze B2, AWS...).
  BACKUP_S3_REGIAO (padrão "auto", que é o do R2; na AWS use a região do bucket) e BACKUP_S3_PASTA (padrão "pumpo/").
  Quanto tempo guardar lá fica na regra de ciclo de vida do próprio bucket.
"""
import gzip
import hashlib
import hmac
import logging
import os
import secrets
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote, urlparse

import requests
from flask import request

from db import DB_NAME

log = logging.getLogger('pumpo.seguranca')
PASTA_DADOS = os.path.dirname(os.path.abspath(DB_NAME))


# ---------- chave secreta ----------

def chave_secreta():
    if os.environ.get('SECRET_KEY'):
        return os.environ['SECRET_KEY']
    arquivo = os.path.join(PASTA_DADOS, '.secret_key')
    try:
        # O_EXCL: com 2 workers subindo juntos, só um cria; o outro lê a mesma chave
        fd = os.open(arquivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(secrets.token_hex(32))
        log.warning('SECRET_KEY não configurada: chave aleatória criada em %s', arquivo)
    except FileExistsError:
        pass
    for _ in range(20):  # o outro worker pode estar no meio da escrita
        with open(arquivo) as f:
            chave = f.read().strip()
        if chave:
            return chave
        time.sleep(0.05)
    raise RuntimeError('Não foi possível ler a chave secreta em ' + arquivo)


# ---------- cabeçalhos ----------

def cabecalhos(resp):
    """Registrar em app.after_request."""
    h = resp.headers
    h.setdefault('X-Content-Type-Options', 'nosniff')
    h.setdefault('X-Frame-Options', 'SAMEORIGIN')
    h.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    h.setdefault('Content-Security-Policy', "frame-ancestors 'self'; object-src 'none'; base-uri 'self'")
    if request.is_secure:
        h.setdefault('Strict-Transport-Security', 'max-age=31536000')
    return resp


# ---------- backup diário ----------

BACKUP_DIR = os.environ.get('BACKUP_DIR', os.path.join(PASTA_DADOS, 'backups'))
BACKUP_DIAS = int(os.environ.get('BACKUP_DIAS', '7'))
_ultimo_dia = None
_trava = threading.Lock()


def _fazer_backup(hoje):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    final = os.path.join(BACKUP_DIR, f'sistema-{hoje}.db')
    tmp = final + '.tmp'
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL)  # outro worker já está fazendo
        os.close(fd)
    except FileExistsError:
        return
    try:
        origem = sqlite3.connect(DB_NAME)
        destino = sqlite3.connect(tmp)
        with destino:
            origem.backup(destino)  # cópia consistente mesmo com o banco em uso
        destino.close()
        origem.close()
        os.replace(tmp, final)
        log.info('backup do banco salvo em %s', final)
        if s3_ativo():
            try:
                enviar_s3(final)
                log.info('backup enviado para o bucket %s', os.environ['BACKUP_S3_BUCKET'])
            except Exception as e:
                log.warning('falha ao enviar o backup para fora do servidor: %s', e)
    except Exception as e:
        log.warning('falha no backup do banco: %s', e)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return
    limite = (date.fromisoformat(hoje) - timedelta(days=BACKUP_DIAS)).isoformat()
    for nome in os.listdir(BACKUP_DIR):
        velho = nome.startswith('sistema-') and nome.endswith('.db') and nome[8:18] < limite
        sobra = nome.endswith('.tmp') and nome[8:18] < hoje  # backup que caiu no meio
        if velho or sobra:
            try:
                os.remove(os.path.join(BACKUP_DIR, nome))
            except OSError:
                pass


def talvez_backup():
    """Registrar em app.before_request: dispara o backup do dia se ainda não existir."""
    global _ultimo_dia
    hoje = date.today().isoformat()
    if _ultimo_dia == hoje or request.endpoint == 'static':
        return
    with _trava:
        if _ultimo_dia == hoje:
            return
        _ultimo_dia = hoje
    if os.path.exists(os.path.join(BACKUP_DIR, f'sistema-{hoje}.db')):
        return
    threading.Thread(target=_fazer_backup, args=(hoje,), daemon=True).start()


# ---------- backup fora do servidor (S3 compatível, assinatura AWS SigV4) ----------

def s3_ativo():
    return all(os.environ.get(k) for k in ('BACKUP_S3_ENDPOINT', 'BACKUP_S3_BUCKET', 'BACKUP_S3_CHAVE', 'BACKUP_S3_SEGREDO'))


def _hmac(chave, texto):
    return hmac.new(chave, texto.encode(), hashlib.sha256).digest()


def assinar_sigv4(metodo, uri, query, cabecalhos, hash_corpo, regiao, servico, chave, segredo, quando):
    """Devolve o cabeçalho Authorization. `cabecalhos` em minúsculas, já com host e x-amz-date."""
    amz, dia = quando.strftime('%Y%m%dT%H%M%SZ'), quando.strftime('%Y%m%d')
    nomes = sorted(cabecalhos)
    assinados = ';'.join(nomes)
    canonico = '\n'.join([metodo, uri, query, ''.join(f"{k}:{cabecalhos[k].strip()}\n" for k in nomes), assinados, hash_corpo])
    escopo = f"{dia}/{regiao}/{servico}/aws4_request"
    texto = '\n'.join(['AWS4-HMAC-SHA256', amz, escopo, hashlib.sha256(canonico.encode()).hexdigest()])
    k = _hmac(_hmac(_hmac(_hmac(('AWS4' + segredo).encode(), dia), regiao), servico), 'aws4_request')
    assinatura = hmac.new(k, texto.encode(), hashlib.sha256).hexdigest()
    return f"AWS4-HMAC-SHA256 Credential={chave}/{escopo}, SignedHeaders={assinados}, Signature={assinatura}"


def enviar_s3(caminho):
    endpoint = os.environ['BACKUP_S3_ENDPOINT'].rstrip('/')
    with open(caminho, 'rb') as f:
        corpo = gzip.compress(f.read())
    nome = os.environ.get('BACKUP_S3_PASTA', 'pumpo/') + os.path.basename(caminho) + '.gz'
    uri = '/' + quote(os.environ['BACKUP_S3_BUCKET'], safe='') + '/' + quote(nome, safe='/-_.~')  # endereço no estilo "caminho"
    quando = datetime.now(timezone.utc)
    hash_corpo = hashlib.sha256(corpo).hexdigest()
    cab = {'host': urlparse(endpoint).netloc, 'x-amz-content-sha256': hash_corpo, 'x-amz-date': quando.strftime('%Y%m%dT%H%M%SZ')}
    cab['authorization'] = assinar_sigv4('PUT', uri, '', dict(cab), hash_corpo, os.environ.get('BACKUP_S3_REGIAO', 'auto'), 's3',
                                         os.environ['BACKUP_S3_CHAVE'], os.environ['BACKUP_S3_SEGREDO'], quando)
    r = requests.put(endpoint + uri, data=corpo, headers=cab, timeout=120)
    if r.status_code >= 300:
        raise RuntimeError(f"bucket respondeu {r.status_code}: {r.text[:200]}")
