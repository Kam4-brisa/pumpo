from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory, abort
import json
import os
import re
import time
import uuid
import secrets
import requests
from datetime import datetime
from werkzeug.middleware.proxy_fix import ProxyFix
import limite
import seguranca
import traducao
from werkzeug.security import check_password_hash, generate_password_hash

# 1. IMPORTS DAS ROTAS QUE VOCÊ REALMENTE TEM NA PASTA
from db import init_db, get_db, criar_aluno_demo, plano_efetivo
from urllib.parse import urlparse, urlencode
from rotas.ia import ia_bp, LIMITE_ALUNOS_FREE, init_tabelas as init_tabelas_ia
from rotas.ia_pro import ia_pro_bp
from rotas.nutri import nutri_bp
from rotas.anamnese import anamnese_bp
from uploads import salvar_imagem, ImagemInvalida, caminho_arquivo, migrar_imagens_do_banco
from rotas.admin import admin_bp
from rotas.org import org_bp
from rotas.acesso import init_tabelas as init_tabelas_acesso, contexto as contexto_acesso, pode_area
from rotas.personal import personal_bp, init_tabelas as init_tabelas_personal, ficha_vigente, proximas_aulas, video_valido
from rotas.avaliacao import avaliacao_bp
from rotas.primeiros_passos import passos_bp
from rotas.comparar import comparar_bp
from rotas.emails import emails_bp, init_tabelas as init_tabelas_emails, talvez_rodar as emails_talvez_rodar, marcar_cadastro
from rotas.seo import seo_bp, marcar_privadas, descoberta, avisar_indexnow, dominio_principal
from rotas import conta_seguranca
from rotas.entrada_aluno import aluno_da_sessao
from rotas.acesso import pode_aluno
from rotas.entrada_aluno import entrada_bp, init_tabelas as init_tabelas_entrada
from rotas.corrida import corrida_bp, init_tabelas as init_tabelas_corrida
from rotas.saude import saude_bp, init_tabelas as init_tabelas_saude
from rotas.conteudo import conteudo_bp
from rotas.metricas import metricas_bp, init_tabelas as init_tabelas_metricas, registrar as registrar_metricas, registrar_cadastro
from rotas.analise import analise_bp
from rotas.importar import importar_bp
from rotas.mensalidades import mensalidades_bp, init_tabelas as init_tabelas_mensalidades
from rotas.pagamento import pagamento_bp, init_tabelas as init_tabelas_pagamento, TERMOS_VERSAO
from rotas.cupons import cupons_bp, init_tabelas as init_tabelas_cupons, cupom_do_visitante

app = Flask(__name__)
app.secret_key = seguranca.chave_secreta()  # SECRET_KEY ou chave aleatória guardada ao lado do banco
# Atrás do proxy do Coolify: usa o IP real do visitante
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
# /en/, /es/tour...: mesma rota, página traduzida no servidor (ver traducao.py)
app.wsgi_app = traducao.PrefixoIdioma(app.wsgi_app)
# Limite por IP e bloqueio temporário: roda antes de tudo
app.before_request(limite.antes_da_requisicao)
app.after_request(limite.depois_da_requisicao)
app.after_request(seguranca.cabecalhos)
# Cookie de sessão: não vai em requisições de outros sites e só trafega por HTTPS em produção
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE', '1') == '1',
    MAX_CONTENT_LENGTH=int(os.environ.get('UPLOAD_MAX_MB', '6')) * 3 * 1024 * 1024,  # até 3 fotos por envio
)

# 2. LIGAR AS ROTAS ATIVAS AO MOTOR DO FLASK
app.register_blueprint(ia_bp)
app.register_blueprint(ia_pro_bp)
app.register_blueprint(nutri_bp)
app.register_blueprint(anamnese_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(org_bp)
app.register_blueprint(analise_bp)
app.register_blueprint(importar_bp)
app.register_blueprint(mensalidades_bp)
app.register_blueprint(pagamento_bp)
app.register_blueprint(personal_bp)
app.register_blueprint(avaliacao_bp)
app.register_blueprint(entrada_bp)
app.register_blueprint(seo_bp)
app.register_blueprint(passos_bp)
app.register_blueprint(comparar_bp)
app.register_blueprint(emails_bp)
app.register_blueprint(corrida_bp)
app.register_blueprint(saude_bp)
app.register_blueprint(metricas_bp)
app.register_blueprint(conteudo_bp)
app.register_blueprint(cupons_bp)
app.register_blueprint(conta_seguranca.seg_bp)
app.before_request(emails_talvez_rodar)
app.before_request(seguranca.talvez_backup)
app.after_request(registrar_metricas)  # roda por último entre estes: vê a página já traduzida/convertida
app.after_request(marcar_privadas)
app.before_request(dominio_principal)
app.before_request(avisar_indexnow)
app.after_request(descoberta)  # depois de traduzir_pagina (after_request roda na ordem inversa)


@app.before_request
def lang_na_url_antiga():
    """/?lang=en (endereço antigo) -> /en/, para cada idioma ter um endereço só."""
    lang = request.args.get('lang')
    if lang in traducao.IDIOMAS and 'pumpo.lang' not in request.environ and traducao.pagina_traduzivel(request.path):
        resto = urlencode([(k, v) for k, v in request.args.items(multi=True) if k != 'lang'])
        return redirect(traducao.caminho_no_idioma(request.path, lang) + (f'?{resto}' if resto else ''), 301)


@app.after_request
def traduzir_pagina(resp):
    lang = request.environ.get('pumpo.lang')
    if lang and resp.status_code == 200 and resp.mimetype == 'text/html' and not resp.direct_passthrough:
        resp.set_data(traducao.traduzir_html(resp.get_data(as_text=True), lang))
        resp.headers['Content-Language'] = traducao.IDIOMAS[lang]['locale']
    return resp


@app.context_processor
def contexto_idioma():
    return {'idioma_pagina': request.environ.get('pumpo.lang', 'pt'), 'idiomas_site': traducao.IDIOMAS,
            'caminho_no_idioma': traducao.caminho_no_idioma, 'pagina_traduzivel': traducao.pagina_traduzivel}

# ==========================================
# ROTAS DE VISUALIZAÇÃO E LOGIN
# ==========================================
def conta_bloqueada(conn, user):
    """Conta inativada pelo admin. Para funcionário, vale o status do dono da equipe."""
    if user['status'] == 0:
        return True
    if user['role'] == 'funcionario' and user['owner_id']:
        dono = conn.execute("SELECT status FROM usuarios WHERE id = ?", (user['owner_id'],)).fetchone()
        return not dono or dono['status'] == 0
    return False

@app.before_request
def bloquear_requisicao_de_outro_site():
    """Proteção contra CSRF: pedidos que alteram dados precisam vir do próprio site.
    O navegador sempre manda Origin (ou Referer) nesses pedidos; se vier de outro domínio, recusa."""
    if request.method in ('GET', 'HEAD', 'OPTIONS') or request.path == '/webhook/asaas':
        return
    origem = request.headers.get('Origin') or request.headers.get('Referer')
    if not origem:
        return  # clientes sem navegador (curl, testes) não carregam cookie de sessão de terceiros
    if urlparse(origem).netloc != request.host:
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({"erro": "Requisição bloqueada."}), 403
        return "Requisição bloqueada.", 403

_cache_numeros = {"quando": 0, "dados": None}

def numeros_publicos():
    # Números da landing, recalculados no máximo a cada 10 minutos
    if _cache_numeros["dados"] and time.time() - _cache_numeros["quando"] < 600:
        return _cache_numeros["dados"]
    conn = get_db()
    dados = {
        "profissionais": conn.execute("SELECT COUNT(*) FROM usuarios WHERE role IN ('comum', 'organizacao', 'funcionario')").fetchone()[0],
        "alunos": conn.execute("SELECT COUNT(*) FROM alunos").fetchone()[0],
    }
    conn.close()
    _cache_numeros.update(quando=time.time(), dados=dados)
    return dados

@app.route('/')
def index():
    conn = get_db()
    cupom = cupom_do_visitante(conn)
    conn.close()
    return render_template('landing.html', numeros=numeros_publicos(), cupom=cupom)

PAGINAS_PAINEL = {'org_panel', 'org_financeiro', 'main_app', 'pagina_treino', 'pagina_perfil', 'pagina_evolucao', 'pagina_calculadoras', 'pagamento.pagina_assinatura', 'pagina_agenda', 'pagina_corrida', 'pagina_analise', 'pagina_mensalidades'}

@app.context_processor
def contexto_painel():
    """Dados do menu lateral (nome, plano e uso de alunos) para as telas internas."""
    if request.endpoint not in PAGINAS_PAINEL or 'user_id' not in session:
        return {}
    conn = get_db()
    user = conn.execute("SELECT id, nome_completo, username, role, owner_id FROM usuarios WHERE id = ?", (session['user_id'],)).fetchone()
    if not user:
        conn.close()
        return {}
    org_id = user['owner_id'] if user['role'] == 'funcionario' and user['owner_id'] else user['id']
    org = conn.execute("SELECT plano, vencimento, limite_alunos FROM usuarios WHERE id = ?", (org_id,)).fetchone()
    qtd = conn.execute("SELECT COUNT(*) FROM alunos WHERE org_id = ?", (org_id,)).fetchone()[0]
    conn.close()
    plano = plano_efetivo(org['plano'], org['vencimento']) if org else 'free'
    limite = (org['limite_alunos'] if org else None) or LIMITE_ALUNOS_FREE
    if plano == 'free': limite = min(limite, LIMITE_ALUNOS_FREE)
    nome = (user['nome_completo'] or user['username'] or '').strip()
    _c = get_db()
    ctx = contexto_acesso(_c) or {}
    _c.close()
    return {"painel": {
        "funcao": ctx.get('funcao', 'completo'), "dono": ctx.get('dono', False),
        "pode_dieta": pode_area(ctx, 'dieta'), "pode_treino": pode_area(ctx, 'treino'), "pode_clinico": pode_area(ctx, 'clinico'),
        "nome": nome, "primeiro_nome": nome.split(' ')[0] if nome else '', "inicial": (nome[:1] or '?').upper(),
        "role": user['role'], "plano": plano, "qtd_alunos": qtd, "limite_alunos": limite,
        "uso_pct": min(100, round(qtd * 100 / limite)) if limite else 0,
    }}

def abrir_sessao(conn, user, metodo='senha'):
    novo_token = str(uuid.uuid4())
    try: sessoes = json.loads(user['sessoes_ativas']) if user['sessoes_ativas'] else []
    except: sessoes = []
    sessoes.append(novo_token)
    limite = user['limite_conexoes'] if user['limite_conexoes'] else 1
    if len(sessoes) > limite: sessoes = sessoes[-limite:]
    conn.execute("UPDATE usuarios SET sessoes_ativas = ?, ultimo_login = ? WHERE id = ?", (json.dumps(sessoes), datetime.now().strftime('%d/%m/%Y %H:%M'), user['id']))
    conn.commit()
    session['user_id'] = user['id']
    session['role'] = user['role']
    session['username'] = user['username']
    session['session_token'] = novo_token
    session['owner_id'] = user['owner_id'] if user['role'] == 'funcionario' else None
    if conta_seguranca.registrar_acesso(conn, user['id'], True, metodo):
        conta_seguranca.avisar_novo_aparelho(user)
    urls = {'admin': '/admin_panel', 'organizacao': '/org_panel', 'funcionario': '/org_panel', 'comum': '/org_panel'}
    destino = session.pop('depois_login', None)
    if destino and destino.startswith('/') and not destino.startswith('//') and user['role'] in ('comum', 'organizacao'):
        return destino
    return urls.get(user['role'], '/app')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        conn = get_db()
        login_digitado = (data.get('username') or '').strip().lower()
        # além do limite por IP, cada conta trava sozinha depois de várias senhas erradas (ataque vindo de muitos IPs)
        trava_conta = 'conta:' + login_digitado[:200]
        ate = limite.bloqueado_ate(trava_conta)
        if ate:
            conn.close()
            return limite.resposta_bloqueio(ate)
        user = conn.execute("SELECT * FROM usuarios WHERE username = ? OR email = ?", (login_digitado, login_digitado)).fetchone()
        if user and user['senha'] and check_password_hash(user['senha'], data.get('senha') or ''):
            if conta_bloqueada(conn, user):
                conn.close()
                return jsonify({"status": "erro", "msg": "Sua conta está inativa. Fale com o suporte pelo WhatsApp."}), 403
            if user['totp_segredo']:  # verificação em duas etapas: a sessão só abre depois do código
                conn.close()
                conta_seguranca.pedir_segundo_fator(user['id'], 'senha')
                return jsonify({"status": "2fa"})
            url = abrir_sessao(conn, user)
            conn.close()
            return jsonify({"status": "sucesso", "url": url})
        if user:
            conta_seguranca.registrar_acesso(conn, user['id'], False, 'senha')
        conn.close()
        if limite.registrar('login_conta', trava_conta):
            return limite.resposta_bloqueio(limite.bloqueado_ate(trava_conta))
        if limite.registrar('login_falha'):
            return limite.resposta_bloqueio(limite.bloqueado_ate(limite.ip_atual()))
        return jsonify({"status": "erro", "msg": "E-mail ou senha incorretos."}), 401
    return render_template('login.html', google_ativo=google_ativo())

# ==========================================
# CADASTRO AUTOMÁTICO (PLANO GRÁTIS)
# ==========================================
_cadastros_por_ip = {}
EMAIL_RE = re.compile(r'[^@\s]+@[^@\s]+\.[a-z]{2,}')

def username_livre(conn, email):
    """Gera um usuário a partir do e-mail (ana.silva@x.com -> ana.silva, ana.silva2...). Continua valendo para o login."""
    base = re.sub(r'[^a-z0-9._]', '', email.split('@')[0].lower())[:25] or 'conta'
    candidato, n = base, 1
    while conn.execute("SELECT 1 FROM usuarios WHERE username = ?", (candidato,)).fetchone():
        n += 1
        candidato = f"{base}{n}"
    return candidato

def criar_conta(conn, nome, email, senha_hash, tipo='comum', google_id=None, obs=''):
    cursor = conn.execute("""INSERT INTO usuarios (username, email, google_id, senha, role, nome_completo, limite_licencas, limite_conexoes, limite_alunos, status, observacao, plano, cor_primaria)
                             VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, 1, ?, 'free', '#4d7c0f')""",
                          (username_livre(conn, email), email, google_id, senha_hash, tipo, nome,
                           1 if tipo == 'organizacao' else 0, LIMITE_ALUNOS_FREE, obs))
    novo_id = cursor.lastrowid
    cupom = cupom_do_visitante(conn)  # veio pelo link de um parceiro
    conn.execute("UPDATE usuarios SET termos_aceitos_em = ?, termos_versao = ?, cupom = ? WHERE id = ?",
                 (datetime.now().isoformat(timespec='seconds'), TERMOS_VERSAO, cupom['codigo'] if cupom else None, novo_id))
    criar_aluno_demo(conn, novo_id)
    marcar_cadastro(conn, novo_id)
    conn.commit()
    registrar_cadastro()
    _cache_numeros["quando"] = 0
    return conn.execute("SELECT * FROM usuarios WHERE id = ?", (novo_id,)).fetchone()

# ==========================================
# LOGIN COM GOOGLE (OAuth). Configure GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET no ambiente.
# ==========================================
def google_ativo():
    return bool(os.environ.get('GOOGLE_CLIENT_ID') and os.environ.get('GOOGLE_CLIENT_SECRET'))

def google_redirect_uri():
    return os.environ.get('GOOGLE_REDIRECT_URI') or url_for('google_callback', _external=True)

@app.route('/auth/google')
def google_login():
    if not google_ativo(): return redirect(url_for('login'))
    session['google_state'] = secrets.token_urlsafe(24)
    session['google_tipo'] = 'organizacao' if request.args.get('tipo') == 'organizacao' else 'comum'
    params = {
        'client_id': os.environ['GOOGLE_CLIENT_ID'], 'redirect_uri': google_redirect_uri(),
        'response_type': 'code', 'scope': 'openid email profile',
        'state': session['google_state'], 'prompt': 'select_account',
    }
    return redirect('https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(params))

@app.route('/auth/google/callback')
def google_callback():
    def falha(msg): return redirect(url_for('login', erro=msg))
    if not google_ativo(): return redirect(url_for('login'))
    state = session.pop('google_state', None)
    if not state or request.args.get('state') != state or not request.args.get('code'):
        return falha('Não foi possível entrar com o Google. Tente de novo.')
    try:
        token = requests.post('https://oauth2.googleapis.com/token', timeout=10, data={
            'code': request.args['code'], 'client_id': os.environ['GOOGLE_CLIENT_ID'],
            'client_secret': os.environ['GOOGLE_CLIENT_SECRET'], 'redirect_uri': google_redirect_uri(),
            'grant_type': 'authorization_code',
        }).json()
        info = requests.get('https://openidconnect.googleapis.com/v1/userinfo', timeout=10,
                            headers={'Authorization': f"Bearer {token['access_token']}"}).json()
    except Exception:
        return falha('O Google não respondeu. Tente de novo.')
    if not info.get('sub') or not info.get('email') or not info.get('email_verified'):
        return falha('Sua conta Google não tem um e-mail verificado.')

    email = info['email'].strip().lower()
    conn = get_db()
    user = conn.execute("SELECT * FROM usuarios WHERE google_id = ?", (info['sub'],)).fetchone()
    if not user:
        user = conn.execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
        if user:  # já tinha conta com senha nesse e-mail: liga ao Google
            conn.execute("UPDATE usuarios SET google_id = ? WHERE id = ?", (info['sub'], user['id']))
            conn.commit()
    if not user:
        user = criar_conta(conn, nome=info.get('name') or email.split('@')[0], email=email, senha_hash='',
                           tipo=session.pop('google_tipo', 'comum'), google_id=info['sub'],
                           obs=f"Cadastro com Google em {datetime.now().strftime('%d/%m/%Y %H:%M')}.")
    if conta_bloqueada(conn, user):
        conn.close()
        return falha('Sua conta está inativa. Fale com o suporte pelo WhatsApp.')
    if user['totp_segredo']:
        conn.close()
        conta_seguranca.pedir_segundo_fator(user['id'], 'google')
        return redirect(url_for('login', etapa='2fa'))
    url = abrir_sessao(conn, user, 'google')
    conn.close()
    return redirect(url)

LIMITE_CADASTROS_IP_HORA = 5

@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'GET':
        if session.get('user_id'): return redirect(url_for('org_panel'))
        return render_template('cadastro.html', google_ativo=google_ativo())

    data = request.get_json(silent=True) or {}
    if data.get('site'):  # campo escondido: só robôs preenchem
        return jsonify({"status": "erro", "msg": "Não foi possível criar a conta."}), 400

    ip = request.remote_addr or '?'
    agora = time.time()
    recentes = [t for t in _cadastros_por_ip.get(ip, []) if agora - t < 3600]
    if len(recentes) >= LIMITE_CADASTROS_IP_HORA:
        return jsonify({"status": "erro", "msg": "Muitas contas criadas a partir desta rede. Tente de novo mais tarde."}), 429

    nome = (data.get('nome') or '').strip()
    email = (data.get('email') or '').strip().lower()
    senha = data.get('senha') or ''
    whatsapp = re.sub(r'\D', '', data.get('whatsapp') or '')
    tipo = 'organizacao' if data.get('tipo') == 'organizacao' else 'comum'
    aceite = data.get('aceite') is True

    erros = {}
    if len(nome) < 3: erros['nome'] = "Informe seu nome."
    if not EMAIL_RE.fullmatch(email): erros['email'] = "Informe um e-mail válido."
    if len(senha) < 8: erros['senha'] = "A senha precisa ter pelo menos 8 caracteres."
    if not 10 <= len(whatsapp) <= 13: erros['whatsapp'] = "Informe um WhatsApp com DDD."
    if not aceite: erros['aceite'] = "Você precisa aceitar os Termos de Uso e a Política de Privacidade."
    if erros: return jsonify({"status": "erro", "erros": erros}), 400

    conn = get_db()
    if conn.execute("SELECT 1 FROM usuarios WHERE email = ? OR username = ?", (email, email)).fetchone():
        conn.close()
        return jsonify({"status": "erro", "erros": {"email": "Já existe uma conta com esse e-mail. Faça login."}}), 400

    user = criar_conta(conn, nome=nome, email=email, senha_hash=generate_password_hash(senha), tipo=tipo,
                       obs=f"Cadastro pelo site em {datetime.now().strftime('%d/%m/%Y %H:%M')}. WhatsApp: {whatsapp}")
    _cadastros_por_ip[ip] = recentes + [agora]
    url = abrir_sessao(conn, user, 'cadastro')
    conn.close()
    return jsonify({"status": "sucesso", "url": url})

# ==========================================
# TERMOS DE USO E POLÍTICA DE PRIVACIDADE (LGPD)
# ==========================================
@app.context_processor
def dados_empresa():
    return {"empresa": {
        "nome": os.environ.get('EMPRESA_NOME', 'Pumpo'),
        "documento": os.environ.get('EMPRESA_DOCUMENTO', ''),
        "email": os.environ.get('CONTATO_EMAIL', ''),
        "whatsapp": "5547992669478",
    }, "termos_versao": TERMOS_VERSAO}

@app.route('/termos')
def termos(): return render_template('legal.html', pagina='termos')

@app.route('/privacidade')
def privacidade(): return render_template('legal.html', pagina='privacidade')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.before_request
def check_concurrent_session():
    if request.endpoint == 'static': return
    if 'user_id' in session:
        conn = get_db()
        user = conn.execute("SELECT sessoes_ativas, status, role, owner_id FROM usuarios WHERE id = ?", (session['user_id'],)).fetchone()
        bloqueada = (not user) or conta_bloqueada(conn, user)
        hoje = datetime.now().date().isoformat()
        if not bloqueada and session.get('visto') != hoje and user['role'] in ('comum', 'organizacao', 'funcionario'):
            # última visita da conta, gravada no dono (vale também quando quem entrou foi alguém da equipe); usada no e-mail de quem sumiu
            dono = user['owner_id'] if user['role'] == 'funcionario' and user['owner_id'] else session['user_id']
            conn.execute("UPDATE usuarios SET visto_em = ? WHERE id = ?", (hoje, dono))
            conn.commit()
            session['visto'] = hoje
        conn.close()
        if bloqueada:
            session.clear()
            if request.path.startswith('/api/'): return jsonify({"erro": "Conta inativa."}), 401
            if request.endpoint not in ('login', 'index', 'tour', 'cadastro', 'termos', 'privacidade'): return redirect(url_for('login'))
            return
        if user['sessoes_ativas']:
            try: sessoes_validas = json.loads(user['sessoes_ativas'])
            except: sessoes_validas = []
            if session.get('session_token') not in sessoes_validas:
                session.clear()
                if request.path.startswith('/api/'): return jsonify({"erro": "Sessão expirada."}), 401
                if request.endpoint != 'login': return redirect(url_for('login'))

@app.route('/uploads/<pasta>/<nome>')
def arquivo_enviado(pasta, nome):
    """Fotos e logos enviados. A logo é pública (aparece no app do aluno e nos PDFs).
    Fotos do corpo e do diário são dados de saúde: só abrem para o profissional que pode ver o aluno,
    para o próprio aluno (cookie do app ou link dele aberto neste navegador) e para o admin."""
    pasta_disco = caminho_arquivo(pasta, nome)
    if not pasta_disco: abort(404)
    if pasta != 'logos':
        if not pode_ver_foto(pasta, nome): abort(404)
        resp = send_from_directory(pasta_disco, nome, max_age=60 * 60 * 24 * 7)
        resp.headers['Cache-Control'] = 'private, max-age=604800'
    else:
        resp = send_from_directory(pasta_disco, nome, max_age=60 * 60 * 24 * 30)
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    return resp

def pode_ver_foto(pasta, nome):
    caminho = f"/uploads/{pasta}/{nome}"
    conn = get_db()
    try:
        if pasta == 'evolucao':
            row = conn.execute("SELECT aluno_id FROM evolucao WHERE ? IN (foto_frente, foto_perfil, foto_costas) LIMIT 1", (caminho,)).fetchone()
        else:
            row = conn.execute("SELECT aluno_id FROM diario_alimentar WHERE foto = ? LIMIT 1", (caminho,)).fetchone()
        if not row: return False
        aluno_id = row['aluno_id']
        if session.get('role') == 'admin': return True
        if session.get('user_id') and pode_aluno(conn, aluno_id): return True
        a = aluno_da_sessao(conn)
        if a and a['aluno_id'] == aluno_id: return True
        tokens = session.get('links_aluno') or []
        return bool(tokens) and conn.execute(
            f"SELECT 1 FROM alunos WHERE id = ? AND token_compartilhamento IN ({','.join('?' * len(tokens))})", (aluno_id, *tokens)).fetchone() is not None
    finally:
        conn.close()

def _pode_pagina(area):
    conn = get_db()
    ok = pode_area(contexto_acesso(conn), area)
    conn.close()
    return ok

@app.route('/agenda')
def pagina_agenda():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    return render_template('agenda.html', role=session.get('role'))

@app.route('/tour')
def tour(): return render_template('tour.html')
@app.route('/admin_panel')
def admin_panel():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    return render_template('admin.html')
@app.route('/org_panel')
def org_panel():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    return render_template('org_panel.html', role=session.get('role'))
@app.route('/org_financeiro')
def org_financeiro():
    if session.get('role') not in ['organizacao', 'comum']: return redirect(url_for('login'))
    return render_template('org_finance.html', role=session.get('role'))
@app.route('/app')
def main_app():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    if not _pode_pagina('dieta'): return redirect(url_for('org_panel'))
    return render_template('index.html', role=session.get('role'))
@app.route('/treino')
def pagina_treino():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    if not _pode_pagina('treino'): return redirect(url_for('org_panel'))
    return render_template('treino.html', role=session.get('role'))
@app.route('/corrida')
def pagina_corrida():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    if not _pode_pagina('treino'): return redirect(url_for('org_panel'))
    return render_template('corrida.html', role=session.get('role'))
@app.route('/mensalidades')
def pagina_mensalidades():
    if session.get('role') not in ['organizacao', 'comum']: return redirect(url_for('login'))
    return render_template('mensalidades.html', role=session.get('role'))
@app.route('/analise')
def pagina_analise():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    if not _pode_pagina('treino'): return redirect(url_for('org_panel'))
    return render_template('analise.html', role=session.get('role'))
@app.route('/perfil')
def pagina_perfil():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    return render_template('perfil.html', role=session.get('role'))
@app.route('/evolucao')
def pagina_evolucao():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    if not _pode_pagina('clinico'): return redirect(url_for('org_panel'))
    return render_template('evolucao.html')
@app.route('/calculadoras')
def pagina_calculadoras():
    if session.get('role') not in ['organizacao', 'funcionario', 'comum']: return redirect(url_for('login'))
    if not _pode_pagina('clinico'): return redirect(url_for('org_panel'))
    return render_template('calculadoras.html', role=session.get('role'))
@app.route('/admin_financeiro')
def admin_financeiro():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    return render_template('admin_finance.html')

# ==========================================
# ROTAS PÚBLICAS DO ALUNO (APP DEDICADO)
# ==========================================
def _aluno_do_token(conn, data):
    """Aluno dono do token enviado pelo app, ou None."""
    token = data.get('token') if isinstance(data, dict) else None
    if not isinstance(token, str) or not token:
        return None
    return conn.execute("SELECT id FROM alunos WHERE token_compartilhamento = ?", (token,)).fetchone()

@app.route('/api/public/checkin', methods=['POST'])
def public_checkin():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    aluno = _aluno_do_token(conn, data)
    if not aluno:
        conn.close()
        return jsonify({"erro": "Aluno não encontrado."}), 404
    peso = _num(data.get('peso'), 0, 400) or None
    feedback = str(data.get('feedback') or '').strip()[:2000]
    if not peso and not feedback:
        conn.close()
        return jsonify({"erro": "Preencha o peso ou o relato."}), 400
    conn.execute("INSERT INTO checkins (aluno_id, data, peso, feedback) VALUES (?, ?, ?, ?)",
                 (aluno['id'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'), peso, feedback))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

@app.route('/api/public/diario/salvar', methods=['POST'])
def salvar_diario_alimentar():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    aluno = _aluno_do_token(conn, data)
    if not aluno:
        conn.close()
        return jsonify({"erro": "Aluno não encontrado."}), 404
    try:
        foto = salvar_imagem(data.get('foto'), 'diario')
    except ImagemInvalida as e:
        conn.close()
        return jsonify({"erro": str(e)}), 400
    conn.execute("INSERT INTO diario_alimentar (aluno_id, data, descricao, analise_ia, foto) VALUES (?, ?, ?, ?, ?)",
                 (aluno['id'], datetime.now().strftime('%Y-%m-%d %H:%M'), str(data.get('descricao') or '')[:2000],
                  str(data.get('analise_ia') or '')[:4000], foto))
    conn.commit()
    conn.close()
    return jsonify({"status": "sucesso"})

def _gravar_series(conn, aluno_id, concluido_id, quando, detalhes):
    """Grava as séries do treino (força, drops, isometria e cardio) e devolve (recordes de carga, volume em kg).
    Tudo vem do app do aluno: cada valor é limitado a uma faixa plausível e o que não tem forma de série é ignorado."""
    series, outras, recordes, volume = [], [], [], 0.0
    for ex in (detalhes if isinstance(detalhes, list) else [])[:40]:
        if not isinstance(ex, dict):
            continue
        nome = str(ex.get('exercicio') or '').strip()[:120]
        if not nome:
            continue
        if ex.get('tipo') == 'cardio':
            dur, dist, fc = _num(ex.get('duracao_min'), 0, 600), _num(ex.get('distancia_km'), 0, 300), int(_num(ex.get('fc_media'), 0, 240))
            if dur or dist:
                outras.append((aluno_id, concluido_id, quando, nome, 1, 0, 0, 'cardio', dur, dist, fc or None))
            continue
        if not isinstance(ex.get('series'), list):
            continue
        lista = [s for s in ex['series'] if isinstance(s, dict)]
        if ex.get('tipo') == 'tempo':  # isometria: segundos em duracao, carga opcional (prancha com anilha)
            n = 0
            for sr in lista[:20]:
                segs, carga = _num(sr.get('segundos'), 0, 3600), _num(sr.get('carga'), 0, 1000)
                if segs:
                    n += 1
                    outras.append((aluno_id, concluido_id, quando, nome, n, carga, 0, 'tempo', segs, None, None))
            continue
        antes = conn.execute("""SELECT MAX(carga) FROM treino_series WHERE aluno_id = ? AND exercicio = ? AND reps > 0
                                AND COALESCE(tipo, 'forca') = 'forca' AND concluido_id != ?""", (aluno_id, nome, concluido_id)).fetchone()[0] or 0
        melhor, n = 0, 0
        for sr in lista[:80]:  # até 20 séries, cada uma com até 3 drops
            carga, reps = _num(sr.get('carga'), 0, 1000), int(_num(sr.get('reps'), 0, 500))
            if sr.get('drop'):
                # queda do drop-set: fica com o número da série e tipo próprio, fora de recordes, 1RM e sugestão de carga
                if n and reps > 0:
                    outras.append((aluno_id, concluido_id, quando, nome, n, carga, reps, 'drop', None, None, None))
                    volume += carga * reps
                continue
            n += 1
            if n > 20:
                break
            series.append((aluno_id, concluido_id, quando, nome, n, carga, reps))
            volume += carga * reps
            if reps > 0:
                melhor = max(melhor, carga)
        if antes and melhor > antes:
            recordes.append({"exercicio": nome, "antes": antes, "agora": melhor})
    conn.executemany("INSERT INTO treino_series (aluno_id, concluido_id, data, exercicio, serie, carga, reps) VALUES (?, ?, ?, ?, ?, ?, ?)", series)
    conn.executemany("""INSERT INTO treino_series (aluno_id, concluido_id, data, exercicio, serie, carga, reps, tipo, duracao, distancia, fc)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", outras)
    return recordes, round(volume, 1), len(series) + len(outras)

DIAS_REGISTRO_ATRAS = 365

def _data_do_treino(valor):
    """Data e hora de um treino registrado depois ('AAAA-MM-DD HH:MM'): até 1 ano atrás e nunca no futuro. None se inválida."""
    try:
        quando = datetime.strptime(str(valor or '').strip().replace('T', ' ')[:16], '%Y-%m-%d %H:%M')
    except ValueError:
        return None
    agora = datetime.now()
    if quando > agora or (agora - quando).days > DIAS_REGISTRO_ATRAS:
        return None
    return quando.strftime('%Y-%m-%d %H:%M')

@app.route('/api/public/treino/concluir', methods=['POST'])
def concluir_treino():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        aluno = _aluno_do_token(conn, data)
        if not aluno:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        treino_nome = str(data.get('treino_nome') or 'Treino')[:120]
        status = str(data.get('status') or 'Concluído')[:60]
        # Treino feito no papel: o aluno informa quando foi
        if data.get('data_realizada'):
            agora = _data_do_treino(data.get('data_realizada'))
            if not agora:
                return jsonify({"erro": "Data inválida: escolha um dia de até 1 ano atrás, sem ser no futuro."}), 400
        else:
            agora = datetime.now().strftime('%Y-%m-%d %H:%M')
        # Toque duplo ou reenvio: o mesmo treino no mesmo minuto não entra de novo
        repetido = conn.execute("SELECT id FROM treinos_concluidos WHERE aluno_id = ? AND data = ? AND treino_nome = ?",
                                (aluno['id'], agora, treino_nome)).fetchone()
        if repetido:
            return jsonify({"status": "sucesso", "recordes": [], "id": repetido['id']})
        cur = conn.execute("INSERT INTO treinos_concluidos (aluno_id, data, treino_nome, status, duracao, volume_total) VALUES (?, ?, ?, ?, ?, 0)",
                           (aluno['id'], agora, treino_nome, status, _num(data.get('duracao_minutos'), 0, 600)))
        recordes, volume, _ = _gravar_series(conn, aluno['id'], cur.lastrowid, agora, data.get('detalhes'))
        conn.execute("UPDATE treinos_concluidos SET volume_total = ? WHERE id = ?", (volume, cur.lastrowid))
        conn.commit()
        return jsonify({"status": "sucesso", "recordes": recordes, "id": cur.lastrowid})
    finally:
        conn.close()

def _treino_do_aluno(conn, aluno_id, concluido_id):
    return conn.execute("SELECT id, data, treino_nome, status, duracao FROM treinos_concluidos WHERE id = ? AND aluno_id = ?",
                        (concluido_id, aluno_id)).fetchone()

@app.route('/api/public/treino_detalhe/<token>/<int:concluido_id>')
def treino_detalhe(token, concluido_id):
    """Séries de um treino já salvo, no mesmo formato que o app manda ao concluir (para o aluno corrigir)."""
    conn = get_db()
    try:
        aluno = _aluno_do_token(conn, {'token': token})
        t = _treino_do_aluno(conn, aluno['id'], concluido_id) if aluno else None
        if not t:
            return jsonify({"erro": "Treino não encontrado."}), 404
        exercicios = {}
        for s in conn.execute("""SELECT exercicio, serie, carga, reps, COALESCE(tipo, 'forca') AS tipo, duracao, distancia, fc
                                 FROM treino_series WHERE concluido_id = ? AND aluno_id = ? ORDER BY id""", (concluido_id, aluno['id'])):
            tipo = 'forca' if s['tipo'] == 'drop' else s['tipo']
            ex = exercicios.setdefault(s['exercicio'], {"exercicio": s['exercicio'], "tipo": tipo, "series": []})
            if tipo == 'cardio':
                ex.update(duracao_min=s['duracao'] or 0, distancia_km=s['distancia'] or 0, fc_media=s['fc'] or 0)
            elif tipo == 'tempo':
                ex['series'].append({"segundos": round(s['duracao'] or 0), "carga": s['carga'] or 0})
            else:
                sr = {"carga": s['carga'] or 0, "reps": s['reps'] or 0}
                if s['tipo'] == 'drop':
                    sr['drop'] = 1
                ex['series'].append(sr)
        return jsonify({"id": t['id'], "data": t['data'], "treino_nome": t['treino_nome'], "duracao_minutos": t['duracao'],
                        "exercicios": list(exercicios.values())})
    finally:
        conn.close()

@app.route('/api/public/treino/editar', methods=['POST'])
def editar_treino():
    """O aluno corrige um treino salvo: troca as séries (e, se mandar, a data e a duração). Só o próprio treino."""
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        aluno = _aluno_do_token(conn, data)
        try:
            concluido_id = int(data.get('id'))
        except (TypeError, ValueError):
            concluido_id = 0
        t = _treino_do_aluno(conn, aluno['id'], concluido_id) if aluno else None
        if not t:
            return jsonify({"erro": "Treino não encontrado."}), 404
        quando = t['data']
        if data.get('data_realizada'):
            quando = _data_do_treino(data.get('data_realizada'))
            if not quando:
                return jsonify({"erro": "Data inválida: escolha um dia de até 1 ano atrás, sem ser no futuro."}), 400
        conn.execute("DELETE FROM treino_series WHERE concluido_id = ? AND aluno_id = ?", (concluido_id, aluno['id']))
        _, volume, total = _gravar_series(conn, aluno['id'], concluido_id, quando, data.get('detalhes'))
        if not total:
            conn.rollback()
            return jsonify({"erro": "O treino precisa ter pelo menos uma série."}), 400
        duracao = _num(data.get('duracao_minutos'), 0, 600) if data.get('duracao_minutos') is not None else t['duracao']
        conn.execute("UPDATE treinos_concluidos SET data = ?, duracao = ?, volume_total = ?, editado_em = ? WHERE id = ?",
                     (quando, duracao, volume, datetime.now().strftime('%Y-%m-%d %H:%M'), concluido_id))
        conn.commit()
        return jsonify({"status": "sucesso", "volume_total_kg": volume})
    finally:
        conn.close()

def _num(v, minimo, maximo):
    """Número vindo do app do aluno, limitado a uma faixa plausível."""
    try: v = float(v)
    except (TypeError, ValueError): return minimo
    return min(max(v, minimo), maximo) if v == v else minimo

@app.route('/api/public/parceiros', methods=['GET'])
def public_parceiros():
    conn = get_db()
    produtos = conn.execute("SELECT * FROM parceiros_produtos ORDER BY categoria, loja").fetchall()
    conn.close()
    return jsonify([dict(p) for p in produtos])

@app.route('/aluno/<token>')
def visualizar_aluno(token):
    conn = get_db()
    aluno = conn.execute("SELECT nome FROM alunos WHERE token_compartilhamento = ?", (token,)).fetchone()
    conn.close()
    if not aluno: return "Página não encontrada ou link expirado.", 404
    session['links_aluno'] = ([token] + [t for t in session.get('links_aluno', []) if t != token])[:5]
    return render_template('view_aluno.html', nome_aluno=aluno['nome'], token=token)

@app.route('/api/public/aluno_data/<token>')
def get_aluno_data(token):
    try:
        conn = get_db()
        aluno_row = conn.execute("SELECT * FROM alunos WHERE token_compartilhamento = ?", (token,)).fetchone()
        if not aluno_row:
            conn.close()
            return jsonify({"erro": "Aluno não encontrado"}), 404

        aluno = dict(aluno_row)
        aluno_id = aluno['id']
        org_id = aluno['org_id']

        cor_primaria = '#4d7c0f'
        logo = ''

        if org_id:
            try:
                user_row = conn.execute("SELECT * FROM usuarios WHERE id = ?", (org_id,)).fetchone()
                if user_row:
                    user_dict = dict(user_row)
                    if 'cor_primaria' in user_dict and user_dict['cor_primaria']: cor_primaria = user_dict['cor_primaria']
                    if 'logo' in user_dict and user_dict['logo']: logo = user_dict['logo']
            except:
                pass

        ultima_dieta = {}
        try:
            dieta_row = conn.execute("SELECT conteudo_json FROM dietas WHERE aluno_id = ?", (aluno_id,)).fetchone()
            if dieta_row and dieta_row['conteudo_json']:
                hist_dieta = json.loads(dieta_row['conteudo_json'])
                if isinstance(hist_dieta, list) and len(hist_dieta) > 0: ultima_dieta = hist_dieta[-1]
                elif isinstance(hist_dieta, dict): ultima_dieta = hist_dieta
        except:
            pass

        ultimo_treino = {}
        try:
            treino_row = conn.execute("SELECT conteudo_json FROM treinos WHERE aluno_id = ?", (aluno_id,)).fetchone()
            if treino_row and treino_row['conteudo_json']:
                hist_treino = json.loads(treino_row['conteudo_json'])
                ultimo_treino = ficha_vigente(hist_treino)
                videos = {r['chave']: r['video'] for r in conn.execute("SELECT chave, video FROM exercicios_midia WHERE org_id = ?", (aluno['org_id'],))}
                for bloco in ultimo_treino.get('ficha') or []:
                    for ex in (bloco or {}).get('exercicios') or []:
                        ex['video'] = video_valido(ex.get('video')) or videos.get(' '.join((ex.get('nome') or '').lower().split()), '')
        except:
            pass

        evolucao_final = []
        try:
            evolucao_rows = conn.execute("SELECT * FROM evolucao WHERE aluno_id = ? ORDER BY data ASC", (aluno_id,)).fetchall()
            evolucao_final = [dict(row) for row in evolucao_rows]
        except:
            pass

        historico_treinos = []
        try:
            treinos_db = conn.execute(
                "SELECT id, data, treino_nome, status, duracao, volume_total, editado_em FROM treinos_concluidos WHERE aluno_id = ? ORDER BY data ASC, id ASC",
                (aluno_id,)
            ).fetchall()

            for t in treinos_db:
                historico_treinos.append({
                    "id": t["id"],
                    "editado": bool(t["editado_em"]),
                    "data": t["data"],
                    "treino_nome": t["treino_nome"],
                    "status": t["status"],
                    "duracao_minutos": t["duracao"],
                    "volume_total_kg": t["volume_total"]
                })
        except Exception as e:
            print("Erro ao carregar historico de treinos:", e)

        cargas = {}
        for r in conn.execute("""SELECT s.exercicio, s.carga, s.reps, s.data,
                                        (SELECT MAX(carga) FROM treino_series x WHERE x.aluno_id = s.aluno_id AND x.exercicio = s.exercicio AND x.reps > 0 AND COALESCE(x.tipo, 'forca') = 'forca') AS recorde
                                 FROM treino_series s WHERE s.aluno_id = ? AND s.reps > 0 AND s.id IN (
                                     SELECT MAX(id) FROM treino_series WHERE aluno_id = ? AND reps > 0 AND COALESCE(tipo, 'forca') = 'forca' GROUP BY exercicio)""", (aluno_id, aluno_id)):
            cargas[r['exercicio']] = {"carga": r['carga'], "reps": r['reps'], "data": r['data'][:10], "recorde": r['recorde']}
        # isometria: último tempo e o maior tempo do exercício
        for r in conn.execute("""SELECT s.exercicio, s.duracao, s.carga, s.data,
                                        (SELECT MAX(duracao) FROM treino_series x WHERE x.aluno_id = s.aluno_id AND x.exercicio = s.exercicio AND x.tipo = 'tempo') AS recorde
                                 FROM treino_series s WHERE s.id IN (
                                     SELECT MAX(id) FROM treino_series WHERE aluno_id = ? AND tipo = 'tempo' GROUP BY exercicio)""", (aluno_id,)):
            cargas[r['exercicio']] = {"segundos": round(r['duracao'] or 0), "carga": r['carga'] or 0, "data": r['data'][:10],
                                      "recorde_segundos": round(r['recorde'] or 0), "tipo": "tempo"}

        aulas = proximas_aulas(conn, aluno_id)
        conn.close()
        return jsonify({
            "proximas_aulas": aulas,
            "ultimas_cargas": cargas,
            "nome": aluno['nome'],
            "peso_inicial": aluno['peso_inicial'],
            "cor_primaria": cor_primaria,
            "logo": logo,
            "dieta": ultima_dieta,
            "treino": ultimo_treino,
            "evolucao": evolucao_final,
            "historico_treinos": historico_treinos
        })

    except Exception as e:
        return jsonify({"erro_interno": str(e)}), 200

# ARRANQUE DO MOTOR
conta_seguranca.ABRIR = abrir_sessao
init_db()
with get_db() as _conn:
    init_tabelas_pagamento(_conn)
    init_tabelas_cupons(_conn)
    init_tabelas_acesso(_conn)
    init_tabelas_entrada(_conn)
    init_tabelas_emails(_conn)
    conta_seguranca.init_tabelas(_conn)
    _conn.execute("""CREATE TABLE IF NOT EXISTS treino_series (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER NOT NULL,
                     concluido_id INTEGER, data TEXT, exercicio TEXT NOT NULL, serie INTEGER, carga REAL, reps INTEGER)""")
    _conn.execute("CREATE INDEX IF NOT EXISTS idx_series_aluno_ex ON treino_series(aluno_id, exercicio)")
    init_tabelas_personal(_conn)
    init_tabelas_corrida(_conn)
    init_tabelas_saude(_conn)
    init_tabelas_metricas(_conn)
    init_tabelas_mensalidades(_conn)
    limite.init_tabelas(_conn)
    init_tabelas_ia(_conn)
    migrar_imagens_do_banco(_conn)
if __name__ == '__main__':
    app.config['SESSION_COOKIE_SECURE'] = False  # local roda em http
    app.run(debug=True)