"""Sobe o Pumpo local com um banco só para gravar os vídeos e prints da landing.

    python ferramentas/midia/servidor.py            # http://127.0.0.1:5055, banco em ferramentas/midia/.work/midia.db

O banco é separado do de verdade (DB_PATH aponta para .work/) e o limite por IP fica desligado,
porque o seed e a gravação fazem muitas requisições seguidas.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
WORK = os.path.join(AQUI, '.work')
os.makedirs(WORK, exist_ok=True)

os.environ.setdefault('DB_PATH', os.path.join(WORK, 'midia.db'))
os.environ.setdefault('UPLOAD_DIR', os.path.join(WORK, 'uploads'))
os.environ.setdefault('ADMIN_PASSWORD', 'midia-admin-123')
os.environ['COOKIE_SECURE'] = '0'
for k in ('SMTP_HOST', 'IA_API_KEY', 'ASAAS_API_KEY', 'GOOGLE_CLIENT_ID'):
    os.environ.pop(k, None)

sys.path.insert(0, RAIZ)
os.chdir(RAIZ)

import limite  # noqa: E402
for k in limite.REGRAS:
    limite.REGRAS[k] = (10 ** 9, 60, 0)

import app as modulo_app  # noqa: E402
modulo_app.LIMITE_CADASTROS_IP_HORA = 10 ** 6  # o seed cria 5 contas seguidas
app = modulo_app.app

# A mensalidade atrasada do vídeo do painel vence dia 10 (seed_atividade.py); no começo do mês nenhuma venceu ainda.
# Só neste servidor de gravação, o status das mensalidades é calculado como se já fosse dia 13.
from datetime import date  # noqa: E402
from rotas import mensalidades as _mensalidades  # noqa: E402
_situacao_mes = _mensalidades.situacao_mes


def _situacao_gravacao(conn, org_id, mes, hoje=None):
    hoje = hoje or date.today()
    return _situacao_mes(conn, org_id, mes, hoje.replace(day=13) if hoje.day < 13 else hoje)


_mensalidades.situacao_mes = _situacao_gravacao

if __name__ == '__main__':
    app.config['SESSION_COOKIE_SECURE'] = False
    app.run(host='127.0.0.1', port=int(os.environ.get('PORTA', '5055')), debug=False, threaded=True)
