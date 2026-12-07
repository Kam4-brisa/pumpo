"""Segurança da conta de quem usa o painel (profissional, equipe e admin).

- Trocar senha (pede a atual) e "esqueci minha senha" por e-mail, com link de 1 hora que só vale uma vez
  (ele carrega um pedaço do hash da senha atual: trocou a senha, o link morre).
- Histórico de acessos (90 dias) e e-mail de aviso quando a conta entra de um aparelho que nunca entrou antes.
- "Sair dos outros aparelhos": derruba todas as sessões menos a atual.
- Verificação em duas etapas (TOTP, o mesmo do Google Authenticator) com 8 códigos de recuperação de uso único.
  Com ela ligada, a senha certa (ou o Google) só abre a sessão depois do código.

app.py liga `abrir_sessao` aqui na subida (ABRIR), porque a sessão é aberta lá.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import struct
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import quote

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

import limite
from db import get_db
from rotas.emails import IDIOMAS, enviar_transacional, smtp_ativo
from rotas.emails_idiomas import CONTA as TEXTOS_IDIOMAS
from traducao import IDIOMAS as IDIOMAS_SITE

seg_bp = Blueprint('conta_seguranca', __name__)
log = logging.getLogger('pumpo.seguranca')

ABRIR = None  # app.abrir_sessao(conn, user, metodo)
PAPEIS = ('admin', 'organizacao', 'comum', 'funcionario')
SENHA_MIN = 8
DIAS_ACESSOS = 90


def init_tabelas(conn):
    for col in ('totp_segredo TEXT', 'totp_pendente TEXT', 'totp_ultimo INTEGER', 'totp_recuperacao TEXT'):
        try:
            conn.execute(f"ALTER TABLE usuarios ADD COLUMN {col}")
        except Exception:
            pass
    conn.execute("""CREATE TABLE IF NOT EXISTS acessos (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL,
                    quando TEXT NOT NULL, ip TEXT, aparelho TEXT, aparelho_txt TEXT, ok INTEGER DEFAULT 1, metodo TEXT)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_acessos_usuario ON acessos(usuario_id, quando)")


# ---------- acessos ----------

def descrever_aparelho(ua):
    ua = ua or ''
    nav = next((n for k, n in (('Edg/', 'Edge'), ('OPR/', 'Opera'), ('SamsungBrowser', 'Samsung Internet'), ('Firefox/', 'Firefox'),
                               ('CriOS', 'Chrome'), ('Chrome/', 'Chrome'), ('Safari/', 'Safari')) if k in ua), '?')
    so = next((n for k, n in (('iPhone', 'iPhone'), ('iPad', 'iPad'), ('Android', 'Android'), ('Windows', 'Windows'),
                              ('Mac OS X', 'Mac'), ('CrOS', 'Chromebook'), ('Linux', 'Linux')) if k in ua), '?')
    return f"{nav} · {so}"


def registrar_acesso(conn, usuario_id, ok=True, metodo='senha'):
    """Grava a tentativa. Devolve True quando é um acesso certo vindo de um aparelho que a conta nunca usou."""
    ua = (request.headers.get('User-Agent') or '')[:300]
    aparelho = hashlib.sha256(ua.encode()).hexdigest()[:16]
    novo = False
    if ok:
        r = conn.execute("SELECT COUNT(*) total, SUM(aparelho = ?) mesmo FROM acessos WHERE usuario_id = ? AND ok = 1",
                         (aparelho, usuario_id)).fetchone()
        novo = bool(r['total']) and not r['mesmo']
    conn.execute("INSERT INTO acessos (usuario_id, quando, ip, aparelho, aparelho_txt, ok, metodo) VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (usuario_id, datetime.now().isoformat(timespec='seconds'), limite.ip_atual(), aparelho,
                  descrever_aparelho(ua), 1 if ok else 0, metodo))
    conn.execute("DELETE FROM acessos WHERE usuario_id = ? AND quando < ?",
                 (usuario_id, (datetime.now() - timedelta(days=DIAS_ACESSOS)).isoformat(timespec='seconds')))
    conn.commit()
    return novo


# ---------- e-mails da conta ----------

def _email_de(user):
    return user['email'] or (user['username'] if '@' in (user['username'] or '') else None)


def _base():
    return (os.environ.get('PUBLIC_URL') or request.url_root).rstrip('/')


TEXTOS = {
    'novo_aparelho': {
        'pt': ("Novo acesso à sua conta Pumpo", "Entraram na sua conta de um aparelho novo.",
               ["Oi, {nome}! Sua conta do Pumpo foi acessada de um aparelho que ainda não tinha sido usado.",
                "Quando: {quando}\nAparelho: {aparelho}\nIP: {ip}",
                "Se foi você, está tudo certo. Se não foi, troque sua senha agora: isso derruba todos os acessos abertos."],
               "Não fui eu: trocar a senha", "Aviso de segurança enviado a todos os acessos de aparelho novo."),
        'en': ("New sign-in to your Pumpo account", "Someone signed in to your account from a new device.",
               ["Hi {nome}! Your Pumpo account was accessed from a device that hadn't been used before.",
                "When: {quando}\nDevice: {aparelho}\nIP: {ip}",
                "If it was you, all good. If not, change your password now: this signs out every open session."],
               "Not me: change password", "Security notice sent for every sign-in from a new device."),
        'es': ("Nuevo acceso a tu cuenta de Pumpo", "Entraron a tu cuenta desde un dispositivo nuevo.",
               ["¡Hola, {nome}! Accedieron a tu cuenta de Pumpo desde un dispositivo que no se había usado antes.",
                "Cuándo: {quando}\nDispositivo: {aparelho}\nIP: {ip}",
                "Si fuiste tú, todo bien. Si no, cambia tu contraseña ahora: eso cierra todos los accesos abiertos."],
               "No fui yo: cambiar la contraseña", "Aviso de seguridad enviado en cada acceso desde un dispositivo nuevo."),
        'zh': ("你的 Pumpo 账户有新的登录", "有人从新设备登录了你的账户。",
               ["{nome}，你好！你的 Pumpo 账户刚刚从一个从未使用过的设备登录。",
                "时间：{quando}\n设备：{aparelho}\nIP：{ip}",
                "如果是你本人，无需操作。如果不是，请立即修改密码：这会退出所有已登录的会话。"],
               "不是我：修改密码", "每次从新设备登录都会发送此安全提醒。"),
        'ja': ("Pumpoアカウントへの新しいログイン", "新しい端末からアカウントにログインがありました。",
               ["{nome}さん、これまで使われていない端末からPumpoアカウントにログインがありました。",
                "日時：{quando}\n端末：{aparelho}\nIP：{ip}",
                "ご本人なら問題ありません。心当たりがなければ、今すぐパスワードを変更してください。開いているすべてのセッションが終了します。"],
               "心当たりがない：パスワードを変更", "新しい端末からのログインごとに送信されるセキュリティ通知です。"),
    },
    'redefinir': {
        'pt': ("Redefinir sua senha do Pumpo", "O link vale por 1 hora.",
               ["Oi, {nome}! Recebemos um pedido para redefinir a senha da sua conta.",
                "Toque no botão abaixo para criar uma senha nova. O link vale por 1 hora e só funciona uma vez.",
                "Se não foi você quem pediu, ignore este e-mail: sua senha continua a mesma."],
               "Criar senha nova", "E-mail enviado porque alguém pediu para redefinir a senha desta conta."),
        'en': ("Reset your Pumpo password", "The link is valid for 1 hour.",
               ["Hi {nome}! We got a request to reset your account password.",
                "Tap the button below to create a new password. The link is valid for 1 hour and works only once.",
                "If you didn't ask for this, ignore this email: your password stays the same."],
               "Create new password", "Sent because someone asked to reset this account's password."),
        'es': ("Restablecer tu contraseña de Pumpo", "El enlace vale por 1 hora.",
               ["¡Hola, {nome}! Recibimos un pedido para restablecer la contraseña de tu cuenta.",
                "Toca el botón de abajo para crear una contraseña nueva. El enlace vale por 1 hora y funciona una sola vez.",
                "Si no lo pediste, ignora este correo: tu contraseña sigue igual."],
               "Crear contraseña nueva", "Enviado porque alguien pidió restablecer la contraseña de esta cuenta."),
        'zh': ("重置你的 Pumpo 密码", "链接 1 小时内有效。",
               ["{nome}，你好！我们收到了重置你账户密码的请求。",
                "点击下方按钮设置新密码。链接 1 小时内有效，且只能使用一次。",
                "如果不是你本人申请，请忽略此邮件，你的密码不会改变。"],
               "设置新密码", "因有人申请重置此账户密码而发送。"),
        'ja': ("Pumpoのパスワード再設定", "リンクの有効期限は1時間です。",
               ["{nome}さん、アカウントのパスワード再設定のリクエストを受け付けました。",
                "下のボタンから新しいパスワードを作成してください。リンクは1時間有効で、1回だけ使えます。",
                "心当たりがない場合はこのメールを無視してください。パスワードは変わりません。"],
               "新しいパスワードを作成", "このアカウントのパスワード再設定がリクエストされたため送信しています。"),
    },
    'senha_trocada': {
        'pt': ("Sua senha do Pumpo foi alterada", "Os outros aparelhos foram desconectados.",
               ["Oi, {nome}! A senha da sua conta do Pumpo acabou de ser alterada ({quando}). Os outros aparelhos foram desconectados.",
                "Se não foi você, redefina a senha agora pelo botão abaixo e fale com a gente pelo WhatsApp."],
               "Redefinir a senha", "Aviso de segurança enviado sempre que a senha muda."),
        'en': ("Your Pumpo password was changed", "Other devices were signed out.",
               ["Hi {nome}! Your Pumpo account password was just changed ({quando}). Other devices were signed out.",
                "If it wasn't you, reset your password now with the button below and contact us on WhatsApp."],
               "Reset password", "Security notice sent whenever the password changes."),
        'es': ("Tu contraseña de Pumpo fue cambiada", "Los otros dispositivos fueron desconectados.",
               ["¡Hola, {nome}! La contraseña de tu cuenta de Pumpo se acaba de cambiar ({quando}). Los otros dispositivos fueron desconectados.",
                "Si no fuiste tú, restablece la contraseña ahora con el botón de abajo y escríbenos por WhatsApp."],
               "Restablecer la contraseña", "Aviso de seguridad enviado cada vez que cambia la contraseña."),
        'zh': ("你的 Pumpo 密码已修改", "其他设备已退出登录。",
               ["{nome}，你好！你的 Pumpo 账户密码刚刚被修改（{quando}），其他设备已退出登录。",
                "如果不是你本人操作，请立即通过下方按钮重置密码，并通过 WhatsApp 联系我们。"],
               "重置密码", "每次密码变更都会发送此安全提醒。"),
        'ja': ("Pumpoのパスワードが変更されました", "他の端末はログアウトされました。",
               ["{nome}さん、Pumpoアカウントのパスワードが変更されました（{quando}）。他の端末はログアウトされました。",
                "心当たりがない場合は、下のボタンからすぐにパスワードを再設定し、WhatsAppでご連絡ください。"],
               "パスワードを再設定", "パスワードが変更されるたびに送信されるセキュリティ通知です。"),
    },
}
# hi, ar, fr, bn, ru, id, de
for _tipo, _textos in TEXTOS_IDIOMAS.items():
    TEXTOS[_tipo].update(_textos)


def _enviar_conta(user, tipo, link, **extra):
    """Monta e envia em segundo plano. Sem SMTP ou sem e-mail, não faz nada."""
    para = _email_de(user)
    if not smtp_ativo() or not para:
        return False
    lang = user['idioma'] if user['idioma'] in IDIOMAS else 'pt'
    assunto, previa, paragrafos, botao, rodape = TEXTOS[tipo][lang]
    dados = {'nome': (user['nome_completo'] or '').strip().split(' ')[0] or para.split('@')[0], **extra}
    paras = [p.format(**dados) for p in paragrafos]

    def mandar():
        try:
            enviar_transacional(para, assunto, previa, paras, botao, link, rodape, IDIOMAS_SITE[lang].get('dir'))
        except Exception as e:
            log.warning('falha ao enviar %s para usuário %s: %s', tipo, user['id'], e)

    threading.Thread(target=mandar, daemon=True).start()
    return True


def avisar_novo_aparelho(user):
    _enviar_conta(user, 'novo_aparelho', _base() + '/esqueci', quando=datetime.now().strftime('%d/%m/%Y %H:%M'),
                  aparelho=descrever_aparelho(request.headers.get('User-Agent')), ip=limite.ip_atual())


# ---------- TOTP (RFC 6238) ----------

def _totp(segredo, passo):
    chave = base64.b32decode(segredo + '=' * (-len(segredo) % 8))
    h = hmac.new(chave, struct.pack('>Q', passo), hashlib.sha1).digest()
    o = h[-1] & 0x0F
    return '%06d' % ((struct.unpack('>I', h[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)


def _passo_do_codigo(segredo, codigo, ultimo=None):
    """Passo de 30 s em que o código vale (aceita 1 passo de folga para relógio atrasado), ou None.
    Um código já usado não vale de novo (ultimo)."""
    agora = int(time.time() // 30)
    for p in (agora - 1, agora, agora + 1):
        if p > (ultimo or 0) and hmac.compare_digest(_totp(segredo, p), codigo):
            return p
    return None


def _hash_rec(codigo):
    return hashlib.sha256(codigo.replace('-', '').lower().encode()).hexdigest()


def _novos_codigos():
    alfabeto = 'abcdefghjkmnpqrstuvwxyz23456789'
    codigos = [''.join(secrets.choice(alfabeto) for _ in range(8)) for _ in range(8)]
    return [f"{c[:4]}-{c[4:]}" for c in codigos]


def conferir_segundo_fator(conn, user, codigo):
    """Código do app autenticador ou de recuperação. Gasta o que for usado."""
    codigo = (codigo or '').strip().replace(' ', '')
    if not user['totp_segredo'] or not codigo:
        return False
    if codigo.isdigit() and len(codigo) == 6:
        p = _passo_do_codigo(user['totp_segredo'], codigo, user['totp_ultimo'])
        if p is None:
            return False
        conn.execute("UPDATE usuarios SET totp_ultimo = ? WHERE id = ?", (p, user['id']))
        conn.commit()
        return True
    lista = json.loads(user['totp_recuperacao'] or '[]')
    h = _hash_rec(codigo)
    if h not in lista:
        return False
    lista.remove(h)
    conn.execute("UPDATE usuarios SET totp_recuperacao = ? WHERE id = ?", (json.dumps(lista), user['id']))
    conn.commit()
    return True


def pedir_segundo_fator(user_id, metodo):
    """Senha (ou Google) certa com 2FA ligado: guarda a etapa pendente por 5 min, sem abrir sessão."""
    depois = session.get('depois_login')
    session.clear()
    if depois:
        session['depois_login'] = depois
    session['dois_fatores'] = {'uid': user_id, 'ate': time.time() + 300, 'metodo': metodo}


@seg_bp.route('/login/2fa', methods=['POST'])
def login_segundo_fator():
    p = session.get('dois_fatores')
    if not p or p['ate'] < time.time():
        session.pop('dois_fatores', None)
        return jsonify({"status": "erro", "msg": "O tempo para digitar o código acabou. Entre de novo.", "voltar": True}), 401
    trava = f"2fa:{p['uid']}"
    ate = limite.bloqueado_ate(trava)
    if ate:
        return limite.resposta_bloqueio(ate)
    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM usuarios WHERE id = ?", (p['uid'],)).fetchone()
        if not user or not conferir_segundo_fator(conn, user, (request.get_json(silent=True) or {}).get('codigo')):
            if user:
                registrar_acesso(conn, user['id'], False, '2fa')
            if limite.registrar('login_conta', trava):
                return limite.resposta_bloqueio(limite.bloqueado_ate(trava))
            if limite.registrar('login_falha'):
                return limite.resposta_bloqueio(limite.bloqueado_ate(limite.ip_atual()))
            return jsonify({"status": "erro", "msg": "Código incorreto."}), 401
        session.pop('dois_fatores', None)
        return jsonify({"status": "sucesso", "url": ABRIR(conn, user, p['metodo'] + '+2fa')})
    finally:
        conn.close()


# ---------- painel: segurança da conta ----------

def _usuario_logado(conn):
    if session.get('role') not in PAPEIS or not session.get('user_id'):
        return None
    return conn.execute("SELECT * FROM usuarios WHERE id = ?", (session['user_id'],)).fetchone()


def _so_esta_sessao(conn, uid):
    conn.execute("UPDATE usuarios SET sessoes_ativas = ? WHERE id = ?", (json.dumps([session.get('session_token')]), uid))


@seg_bp.route('/api/conta/seguranca')
def resumo():
    conn = get_db()
    try:
        u = _usuario_logado(conn)
        if not u:
            return jsonify({"erro": "Negado"}), 403
        acessos = conn.execute("""SELECT quando, ip, aparelho_txt, ok, metodo FROM acessos WHERE usuario_id = ?
                                  ORDER BY id DESC LIMIT 12""", (u['id'],)).fetchall()
        try:
            abertas = len(json.loads(u['sessoes_ativas'] or '[]'))
        except ValueError:
            abertas = 1
        return jsonify({"tem_senha": bool(u['senha']), "dois_fatores": bool(u['totp_segredo']),
                        "codigos_restantes": len(json.loads(u['totp_recuperacao'] or '[]')), "sessoes": abertas,
                        "acessos": [dict(a) for a in acessos]})
    finally:
        conn.close()


@seg_bp.route('/api/conta/senha', methods=['POST'])
def trocar_senha():
    d = request.get_json(silent=True) or {}
    nova = d.get('nova') or ''
    conn = get_db()
    try:
        u = _usuario_logado(conn)
        if not u:
            return jsonify({"erro": "Negado"}), 403
        trava = f"senha:{u['id']}"
        ate = limite.bloqueado_ate(trava)
        if ate:
            return limite.resposta_bloqueio(ate)
        if u['senha'] and not check_password_hash(u['senha'], d.get('atual') or ''):
            if limite.registrar('login_conta', trava):
                return limite.resposta_bloqueio(limite.bloqueado_ate(trava))
            return jsonify({"erro": "A senha atual está incorreta.", "campo": "atual"}), 400
        if len(nova) < SENHA_MIN:
            return jsonify({"erro": f"A senha nova precisa ter pelo menos {SENHA_MIN} caracteres.", "campo": "nova"}), 400
        if u['senha'] and check_password_hash(u['senha'], nova):
            return jsonify({"erro": "A senha nova é igual à atual.", "campo": "nova"}), 400
        conn.execute("UPDATE usuarios SET senha = ? WHERE id = ?", (generate_password_hash(nova), u['id']))
        _so_esta_sessao(conn, u['id'])
        conn.commit()
        _enviar_conta(u, 'senha_trocada', _base() + '/esqueci', quando=datetime.now().strftime('%d/%m/%Y %H:%M'))
        return jsonify({"status": "sucesso"})
    finally:
        conn.close()


@seg_bp.route('/api/conta/sair_outros', methods=['POST'])
def sair_dos_outros():
    conn = get_db()
    try:
        u = _usuario_logado(conn)
        if not u:
            return jsonify({"erro": "Negado"}), 403
        _so_esta_sessao(conn, u['id'])
        conn.commit()
        return jsonify({"status": "sucesso"})
    finally:
        conn.close()


@seg_bp.route('/api/conta/2fa/iniciar', methods=['POST'])
def iniciar_2fa():
    conn = get_db()
    try:
        u = _usuario_logado(conn)
        if not u:
            return jsonify({"erro": "Negado"}), 403
        if u['totp_segredo']:
            return jsonify({"erro": "A verificação em duas etapas já está ligada."}), 400
        segredo = base64.b32encode(secrets.token_bytes(20)).decode().rstrip('=')
        conn.execute("UPDATE usuarios SET totp_pendente = ? WHERE id = ?", (segredo, u['id']))
        conn.commit()
        conta = _email_de(u) or u['username']
        uri = f"otpauth://totp/Pumpo:{quote(conta)}?secret={segredo}&issuer=Pumpo&digits=6&period=30"
        return jsonify({"segredo": ' '.join(segredo[i:i + 4] for i in range(0, len(segredo), 4)), "uri": uri})
    finally:
        conn.close()


@seg_bp.route('/api/conta/2fa/ativar', methods=['POST'])
def ativar_2fa():
    codigo = ((request.get_json(silent=True) or {}).get('codigo') or '').strip().replace(' ', '')
    conn = get_db()
    try:
        u = _usuario_logado(conn)
        if not u or not u['totp_pendente']:
            return jsonify({"erro": "Comece a configuração de novo."}), 400
        p = _passo_do_codigo(u['totp_pendente'], codigo) if codigo.isdigit() and len(codigo) == 6 else None
        if p is None:
            if limite.registrar('login_conta', f"2fa-ativar:{u['id']}"):
                return limite.resposta_bloqueio(limite.bloqueado_ate(f"2fa-ativar:{u['id']}"))
            return jsonify({"erro": "Código incorreto. Confira o horário do celular e tente o código novo."}), 400
        codigos = _novos_codigos()
        conn.execute("""UPDATE usuarios SET totp_segredo = totp_pendente, totp_pendente = NULL, totp_ultimo = ?,
                        totp_recuperacao = ? WHERE id = ?""", (p, json.dumps([_hash_rec(c) for c in codigos]), u['id']))
        _so_esta_sessao(conn, u['id'])
        conn.commit()
        return jsonify({"status": "sucesso", "codigos": codigos})
    finally:
        conn.close()


def _exige_codigo(conn):
    u = _usuario_logado(conn)
    if not u or not u['totp_segredo']:
        return None, (jsonify({"erro": "A verificação em duas etapas não está ligada."}), 400)
    trava = f"2fa:{u['id']}"
    ate = limite.bloqueado_ate(trava)
    if ate:
        return None, limite.resposta_bloqueio(ate)
    if not conferir_segundo_fator(conn, u, (request.get_json(silent=True) or {}).get('codigo')):
        limite.registrar('login_conta', trava)
        return None, (jsonify({"erro": "Código incorreto."}), 400)
    return u, None


@seg_bp.route('/api/conta/2fa/desativar', methods=['POST'])
def desativar_2fa():
    conn = get_db()
    try:
        u, erro = _exige_codigo(conn)
        if erro:
            return erro
        conn.execute("""UPDATE usuarios SET totp_segredo = NULL, totp_pendente = NULL, totp_ultimo = NULL,
                        totp_recuperacao = NULL WHERE id = ?""", (u['id'],))
        conn.commit()
        return jsonify({"status": "sucesso"})
    finally:
        conn.close()


@seg_bp.route('/api/conta/2fa/novos_codigos', methods=['POST'])
def novos_codigos():
    conn = get_db()
    try:
        u, erro = _exige_codigo(conn)
        if erro:
            return erro
        codigos = _novos_codigos()
        conn.execute("UPDATE usuarios SET totp_recuperacao = ? WHERE id = ?", (json.dumps([_hash_rec(c) for c in codigos]), u['id']))
        conn.commit()
        return jsonify({"status": "sucesso", "codigos": codigos})
    finally:
        conn.close()


# ---------- esqueci minha senha ----------

def _serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='redefinir-senha')


def _marca_senha(senha_hash):
    return hashlib.sha256((senha_hash or '').encode()).hexdigest()[:16]


@seg_bp.route('/esqueci', methods=['GET', 'POST'])
def esqueci():
    if request.method == 'GET':
        return render_template('senha.html', modo='esqueci')
    if limite.registrar('esqueci'):
        return limite.resposta_bloqueio(limite.bloqueado_ate(limite.ip_atual()))
    email = ((request.get_json(silent=True) or {}).get('email') or '').strip().lower()
    # o link leva um token: o endereço dele vem só de PUBLIC_URL, nunca do cabeçalho Host do pedido
    # (senão alguém pediria a redefinição com um domínio falso e receberia o token)
    if not smtp_ativo() or not os.environ.get('PUBLIC_URL'):
        if smtp_ativo():
            log.warning('PUBLIC_URL não configurada: "esqueci minha senha" desligado')
        return jsonify({"status": "erro", "msg": "Não conseguimos enviar e-mail agora. Fale com a gente pelo WhatsApp."}), 503
    if email:
        conn = get_db()
        u = conn.execute(f"SELECT * FROM usuarios WHERE (email = ? OR username = ?) AND role IN ({','.join('?' * len(PAPEIS))})",
                         (email, email, *PAPEIS)).fetchone()
        conn.close()
        if u and u['status'] != 0 and _email_de(u):
            token = _serializer().dumps({'u': u['id'], 'h': _marca_senha(u['senha'])})
            _enviar_conta(u, 'redefinir', f"{os.environ['PUBLIC_URL'].rstrip('/')}/redefinir?t={token}")
    # mesma resposta exista ou não a conta: ninguém descobre quais e-mails estão cadastrados
    return jsonify({"status": "sucesso"})


def _usuario_do_token(conn, token):
    try:
        d = _serializer().loads(token or '', max_age=3600)
    except SignatureExpired:
        return None, 'expirado'
    except BadSignature:
        return None, 'invalido'
    u = conn.execute("SELECT * FROM usuarios WHERE id = ?", (d.get('u'),)).fetchone()
    if not u or not hmac.compare_digest(_marca_senha(u['senha']), d.get('h', '')):
        return None, 'usado'
    return u, None


@seg_bp.route('/redefinir', methods=['GET', 'POST'])
def redefinir():
    if request.method == 'GET':
        conn = get_db()
        u, _ = _usuario_do_token(conn, request.args.get('t'))
        conn.close()
        return render_template('senha.html', modo='redefinir' if u else 'expirado', token=request.args.get('t', ''))
    d = request.get_json(silent=True) or {}
    nova = d.get('nova') or ''
    conn = get_db()
    try:
        u, _ = _usuario_do_token(conn, d.get('t'))
        if not u:
            return jsonify({"status": "erro", "msg": "Este link expirou ou já foi usado. Peça um novo."}), 400
        if len(nova) < SENHA_MIN:
            return jsonify({"status": "erro", "msg": f"A senha precisa ter pelo menos {SENHA_MIN} caracteres."}), 400
        # senha nova derruba todos os acessos abertos; a verificação em duas etapas continua valendo
        conn.execute("UPDATE usuarios SET senha = ?, sessoes_ativas = '[]' WHERE id = ?", (generate_password_hash(nova), u['id']))
        conn.commit()
        return jsonify({"status": "sucesso", "url": "/login"})
    finally:
        conn.close()
