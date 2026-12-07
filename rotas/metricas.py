"""Métricas do site (vitrine), sem cookie e sem guardar IP, no estilo do Plausible.

- Cada visita às páginas públicas vira uma linha em site_visitas: dia, página, idioma, origem (site de onde veio ou
  utm_source), país (cabeçalho da Cloudflare), aparelho e, se for robô, qual (Googlebot, GPTBot, ClaudeBot...).
- O visitante é um código anônimo: hash de IP + navegador + dia + chave secreta. Muda todo dia, então não dá para
  seguir ninguém entre dias e o IP nunca é gravado. Por isso "visitas" = pessoas por dia (soma dos dias no período).
- Cadastro de conta vira um evento com o mesmo código do dia: dá a conversão visita -> cadastro e a origem do cadastro.
- Robôs também contam quando leem llms.txt, llms-full.txt, pricing.md, sitemap e robots (é o que mostra se as IAs
  estão lendo o site), mas ficam fora dos números de pessoas.
"""
import hashlib
import os
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

from flask import Blueprint, current_app, jsonify, request, session

from db import get_db

metricas_bp = Blueprint('metricas', __name__)

DIAS_GUARDADOS = 400
BRASILIA = timezone(timedelta(hours=-3))  # sem horário de verão desde 2019
ARQUIVOS_ROBO = ('/llms.txt', '/llms-full.txt', '/pricing.md', '/sitemap.xml', '/robots.txt')

# nome mostrado -> trecho do User-Agent (ordem importa: o primeiro que bater)
ROBOS = (
    ('ChatGPT (busca)', 'OAI-SearchBot'), ('ChatGPT (usuário)', 'ChatGPT-User'), ('OpenAI (treino)', 'GPTBot'),
    ('Claude (busca)', 'Claude-SearchBot'), ('Claude (usuário)', 'Claude-User'), ('Claude (treino)', 'ClaudeBot'),
    ('Anthropic', 'anthropic-ai'), ('Perplexity', 'Perplexity'), ('Google IA', 'Google-Extended'), ('Gemini', 'Gemini'),
    ('Apple IA', 'Applebot-Extended'), ('Meta IA', 'meta-externalagent'), ('Common Crawl', 'CCBot'), ('ByteDance', 'Bytespider'),
    ('Googlebot', 'Googlebot'), ('Bing', 'bingbot'), ('Applebot', 'Applebot'), ('DuckDuckGo', 'DuckDuckBot'), ('Yandex', 'YandexBot'),
    ('Baidu', 'Baiduspider'), ('WhatsApp (prévia)', 'WhatsApp'), ('Facebook (prévia)', 'facebookexternalhit'),
    ('Instagram (prévia)', 'Instagram'), ('Telegram (prévia)', 'TelegramBot'), ('X (prévia)', 'Twitterbot'),
    ('LinkedIn (prévia)', 'LinkedInBot'), ('Slack (prévia)', 'Slackbot'), ('Discord (prévia)', 'Discordbot'),
    ('Ahrefs', 'AhrefsBot'), ('Semrush', 'SemrushBot'),
)
ROBO_GENERICO = re.compile(r'bot|crawl|spider|slurp|curl|wget|python-requests|python-urllib|httpx|go-http|headless|scrapy|axios|node-fetch|java/', re.I)
# origem: domínio do referrer -> nome curto
ORIGENS = (
    ('google.', 'Google'), ('bing.com', 'Bing'), ('duckduckgo', 'DuckDuckGo'), ('yahoo.', 'Yahoo'), ('yandex.', 'Yandex'),
    ('chatgpt.com', 'ChatGPT'), ('chat.openai', 'ChatGPT'), ('perplexity', 'Perplexity'), ('claude.ai', 'Claude'),
    ('gemini.google', 'Gemini'), ('copilot.microsoft', 'Copilot'), ('instagram', 'Instagram'), ('facebook', 'Facebook'),
    ('fb.', 'Facebook'), ('whatsapp', 'WhatsApp'), ('wa.me', 'WhatsApp'), ('t.co', 'X'), ('twitter', 'X'), ('x.com', 'X'),
    ('linkedin', 'LinkedIn'), ('youtube', 'YouTube'), ('tiktok', 'TikTok'), ('t.me', 'Telegram'), ('telegram', 'Telegram'),
)


def init_tabelas(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS site_visitas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT NOT NULL, dia TEXT NOT NULL, caminho TEXT, lang TEXT,
        visitante TEXT, origem TEXT, pais TEXT, aparelho TEXT, robo TEXT, evento TEXT NOT NULL DEFAULT 'visita')""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_site_visitas_dia ON site_visitas(dia)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_site_visitas_visitante ON site_visitas(visitante, dia)")
    try: conn.execute("ALTER TABLE site_visitas ADD COLUMN campanha TEXT")
    except Exception: pass
    conn.execute("DELETE FROM site_visitas WHERE dia < ?", ((date.today() - timedelta(days=DIAS_GUARDADOS)).isoformat(),))


def qual_robo(ua):
    for nome, trecho in ROBOS:
        if trecho.lower() in ua.lower():
            return nome
    return 'Outro robô' if not ua or ROBO_GENERICO.search(ua) else None


def _ip():
    return (request.headers.get('CF-Connecting-IP') or (request.headers.get('X-Forwarded-For') or '').split(',')[0].strip()
            or request.remote_addr or '')


def visitante():
    """Código anônimo do dia: o mesmo IP + navegador dá o mesmo código só até a meia-noite."""
    chave = current_app.secret_key if isinstance(current_app.secret_key, str) else str(current_app.secret_key)
    bruto = f"{chave}|{date.today().isoformat()}|{_ip()}|{request.headers.get('User-Agent', '')}"
    return hashlib.sha256(bruto.encode()).hexdigest()[:16]


def origem():
    utm = (request.args.get('utm_source') or request.args.get('ref') or '').strip()[:40]
    if utm:
        return utm.lower()
    ref = request.referrer or ''
    host = (urlparse(ref).hostname or '').lower().removeprefix('www.')
    if not host or host == request.host.split(':')[0].lower().removeprefix('www.') or host.endswith(('pumpo.app', 'visualiza.page')):
        return None
    for trecho, nome in ORIGENS:
        if trecho in host:
            return nome
    return host[:60]


def aparelho(ua):
    if re.search(r'iPad|Tablet', ua):
        return 'tablet'
    return 'celular' if re.search(r'Mobi|Android|iPhone', ua) else 'computador'


def _gravar(caminho, evento='visita', robo=None):
    ua = request.headers.get('User-Agent', '')
    agora = datetime.now()
    conn = get_db()
    try:
        vis = visitante()
        org = origem()
        if evento == 'cadastro' and not org:  # cadastro herda a origem da 1ª visita do dia
            r = conn.execute("SELECT origem FROM site_visitas WHERE visitante = ? AND dia = ? AND origem IS NOT NULL ORDER BY id LIMIT 1",
                             (vis, agora.date().isoformat())).fetchone()
            org = r['origem'] if r else None
        campanha = (request.args.get('utm_campaign') or '').strip().lower()[:60] or None
        conn.execute("""INSERT INTO site_visitas (quando, dia, caminho, lang, visitante, origem, pais, aparelho, robo, evento, campanha)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                     (agora.isoformat(timespec='seconds'), agora.date().isoformat(), caminho[:120],
                      request.environ.get('pumpo.lang', 'pt'), vis, org, (request.headers.get('CF-IPCountry') or '')[:2].upper() or None,
                      aparelho(ua), robo, evento, campanha))
        conn.commit()
    finally:
        conn.close()


def registrar(resp):
    """Registrar em app.after_request: conta as visitas à vitrine (e robôs lendo os arquivos para IA)."""
    from rotas.seo import publica
    try:
        if request.method != 'GET' or resp.status_code != 200 or current_app.testing:
            return resp
        # pedido que o próprio servidor faz (montar o llms-full.txt): não é visita. Só vale vindo de dentro,
        # sem passar pela Cloudflare (de fora, o cabeçalho é ignorado e a visita conta normalmente)
        if request.headers.get('X-Pumpo-Interno') and not request.headers.get('CF-Connecting-IP'):
            return resp
        if (request.headers.get('Sec-Purpose') or request.headers.get('Purpose') or '').startswith('prefetch'):
            return resp
        caminho = request.path
        ua = request.headers.get('User-Agent', '')
        robo = qual_robo(ua)
        pagina = publica(caminho) and resp.mimetype in ('text/html', 'text/markdown')
        if pagina or (robo and caminho in ARQUIVOS_ROBO):
            _gravar(caminho, robo=robo)
    except Exception as e:  # métrica nunca derruba a página
        print('Métricas:', e)
    return resp


def registrar_cadastro():
    """Chamado na criação da conta."""
    try:
        if not current_app.testing:
            _gravar(request.path, evento='cadastro')
    except Exception as e:
        print('Métricas:', e)


# ---------------------------------------------------------------- painel do admin
@metricas_bp.route('/api/admin/metricas')
def painel():
    if session.get('role') != 'admin':
        return jsonify({}), 403
    dias = min(max(request.args.get('dias', type=int) or 30, 1), 365)
    hoje = date.today()
    ini = (hoje - timedelta(days=dias - 1)).isoformat()
    ini_ant = (hoje - timedelta(days=2 * dias - 1)).isoformat()
    conn = get_db()
    try:
        def totais(de, ate):
            r = conn.execute("""SELECT COUNT(DISTINCT CASE WHEN evento = 'visita' THEN dia || visitante END) AS visitas,
                                       SUM(evento = 'visita') AS paginas, SUM(evento = 'cadastro') AS cadastros
                                FROM site_visitas WHERE robo IS NULL AND dia BETWEEN ? AND ?""", (de, ate)).fetchone()
            v, p, c = r['visitas'] or 0, r['paginas'] or 0, r['cadastros'] or 0
            return {'visitas': v, 'paginas': p, 'cadastros': c, 'conversao': round(c / v * 100, 1) if v else None}

        atual = totais(ini, hoje.isoformat())
        anterior = totais(ini_ant, (hoje - timedelta(days=dias)).isoformat())

        por_dia = {r['dia']: r for r in conn.execute(
            """SELECT dia, COUNT(DISTINCT CASE WHEN evento = 'visita' THEN visitante END) AS visitas,
                      SUM(evento = 'visita') AS paginas, SUM(evento = 'cadastro') AS cadastros
               FROM site_visitas WHERE robo IS NULL AND dia >= ? GROUP BY dia""", (ini,))}
        serie = []
        for i in range(dias):
            d = (hoje - timedelta(days=dias - 1 - i)).isoformat()
            r = por_dia.get(d)
            serie.append({'dia': d, 'visitas': r['visitas'] if r else 0, 'paginas': r['paginas'] if r else 0, 'cadastros': r['cadastros'] if r else 0})

        # cada pessoa-dia (sessão): páginas, se viu o tour, se abriu o cadastro, se criou conta, hora da 1ª página
        sessoes = conn.execute("""SELECT SUM(evento = 'visita') AS paginas, MAX(caminho = '/tour' AND evento = 'visita') AS tour,
                                         MAX(caminho = '/cadastro' AND evento = 'visita') AS abriu_cadastro, MAX(evento = 'cadastro') AS cadastrou,
                                         MIN(substr(quando, 12, 2)) AS hora, strftime('%w', dia) AS semana
                                  FROM site_visitas WHERE robo IS NULL AND dia >= ? GROUP BY dia, visitante""", (ini,)).fetchall()
        com_visita = [s for s in sessoes if s['paginas']]
        # os nomes das etapas ficam na tela (templates/admin.html), para serem traduzidos
        funil = [{'etapa': 'visitaram', 'qtd': len(com_visita)},
                 {'etapa': 'tour', 'qtd': sum(1 for s in com_visita if s['tour'])},
                 {'etapa': 'abriu_cadastro', 'qtd': sum(1 for s in com_visita if s['abriu_cadastro'])},
                 {'etapa': 'cadastrou', 'qtd': sum(1 for s in sessoes if s['cadastrou'])}]
        engajamento = {'paginas_por_visita': round(sum(s['paginas'] for s in com_visita) / len(com_visita), 1) if com_visita else None,
                       'uma_pagina_pct': round(sum(1 for s in com_visita if s['paginas'] == 1) / len(com_visita) * 100) if com_visita else None}
        horas = [0] * 24
        semana = [0] * 7  # 0 = domingo
        # 'quando' está no horário do servidor (no Docker, UTC): mostra no horário de Brasília
        ajuste = round((datetime.now(BRASILIA).replace(tzinfo=None) - datetime.now()).total_seconds() / 3600)
        for s in com_visita:
            if s['hora'] and s['hora'].isdigit():
                horas[(int(s['hora']) + ajuste) % 24] += 1
            semana[int(s['semana'])] += 1

        def ranking(coluna, limite=10, vazio='Direto'):
            """Cada pessoa-dia conta uma vez, com o valor da 1ª página dela no dia (a origem de quem veio do Google e
            depois abriu o tour continua Google). O cadastro também vai para esse valor."""
            linhas = conn.execute(f"""WITH s AS (
                    SELECT dia, visitante, MAX(evento = 'visita') AS viu, MAX(evento = 'cadastro') AS cad,
                           (SELECT v2.{coluna} FROM site_visitas v2 WHERE v2.dia = v.dia AND v2.visitante = v.visitante
                              AND v2.robo IS NULL AND v2.{coluna} IS NOT NULL ORDER BY v2.id LIMIT 1) AS valor
                    FROM site_visitas v WHERE robo IS NULL AND dia >= ? GROUP BY dia, visitante)
                SELECT COALESCE(valor, ?) AS nome, SUM(viu) AS visitas, SUM(cad) AS cadastros
                FROM s GROUP BY 1 HAVING SUM(viu) > 0 ORDER BY visitas DESC LIMIT ?""", (ini, vazio, limite)).fetchall()
            return [dict(r) for r in linhas]

        paginas = [dict(r) for r in conn.execute(
            """SELECT caminho AS nome, COUNT(*) AS paginas, COUNT(DISTINCT dia || visitante) AS visitas FROM site_visitas
               WHERE robo IS NULL AND evento = 'visita' AND dia >= ? GROUP BY caminho ORDER BY visitas DESC LIMIT 12""", (ini,))]
        robos = [dict(r) for r in conn.execute(
            """SELECT robo AS nome, COUNT(*) AS acessos, MAX(quando) AS ultimo,
                      SUM(caminho IN ('/llms.txt', '/llms-full.txt', '/pricing.md')) AS arquivos_ia
               FROM site_visitas WHERE robo IS NOT NULL AND dia >= ? GROUP BY robo ORDER BY acessos DESC LIMIT 20""", (ini,))]
        campanhas = [c for c in ranking('campanha', vazio='') if c['nome']]
        return jsonify({'dias': dias, 'atual': atual, 'anterior': anterior, 'serie': serie, 'paginas': paginas,
                        'funil': funil, 'engajamento': engajamento, 'horas': horas, 'semana': semana, 'campanhas': campanhas,
                        'origens': ranking('origem'), 'idiomas': ranking('lang', vazio='pt'), 'paises': ranking('pais', vazio='?'),
                        'aparelhos': ranking('aparelho', vazio='?'), 'robos': robos})
    finally:
        conn.close()


@metricas_bp.route('/api/admin/produto')
def produto():
    """Uso do Pumpo no período, comparado com o período anterior. O aluno de exemplo (demo) não conta."""
    if session.get('role') != 'admin':
        return jsonify({}), 403
    from db import NOME_ALUNO_DEMO
    dias = min(max(request.args.get('dias', type=int) or 30, 1), 365)
    hoje = date.today()
    conn = get_db()
    try:
        def periodo(de, ate):
            ate_fim = ate + 'T23:59:59'
            reais = "SELECT id FROM alunos WHERE nome != ?"
            def n(sql, *a):
                return conn.execute(sql, a).fetchone()[0] or 0
            ativos = n(f"""SELECT COUNT(DISTINCT aluno_id) FROM (
                SELECT aluno_id FROM treinos_concluidos WHERE data BETWEEN ? AND ?
                UNION ALL SELECT aluno_id FROM diario_alimentar WHERE data BETWEEN ? AND ?
                UNION ALL SELECT aluno_id FROM checkins WHERE data BETWEEN ? AND ?
                UNION ALL SELECT aluno_id FROM corridas WHERE data BETWEEN ? AND ?
                UNION ALL SELECT aluno_id FROM aluno_sessoes WHERE usado_em BETWEEN ? AND ?)
                WHERE aluno_id IN ({reais})""", *([de, ate_fim] * 5), NOME_ALUNO_DEMO)
            return {
                'profissionais_ativos': n("""SELECT COUNT(*) FROM usuarios WHERE role IN ('organizacao', 'comum') AND visto_em BETWEEN ? AND ?""", de, ate),
                'contas_novas': n("SELECT COUNT(*) FROM usuarios WHERE role IN ('organizacao', 'comum') AND criado_em BETWEEN ? AND ?", de, ate_fim),
                'alunos_ativos': ativos,
                'treinos': n(f"SELECT COUNT(*) FROM treinos_concluidos WHERE data BETWEEN ? AND ? AND COALESCE(status, '') != 'Descansou' AND aluno_id IN ({reais})", de, ate_fim, NOME_ALUNO_DEMO),
                'refeicoes': n(f"SELECT COUNT(*) FROM diario_alimentar WHERE data BETWEEN ? AND ? AND aluno_id IN ({reais})", de, ate_fim, NOME_ALUNO_DEMO),
                'corridas': n(f"SELECT COUNT(*) FROM corridas WHERE data BETWEEN ? AND ? AND aluno_id IN ({reais})", de, ate_fim, NOME_ALUNO_DEMO),
                'checkins': n(f"SELECT COUNT(*) FROM checkins WHERE data BETWEEN ? AND ? AND aluno_id IN ({reais})", de, ate_fim, NOME_ALUNO_DEMO),
                'relogio': n(f"SELECT COUNT(DISTINCT aluno_id) FROM saude_dias WHERE dia BETWEEN ? AND ? AND aluno_id IN ({reais})", de, ate, NOME_ALUNO_DEMO),
            }

        ini = (hoje - timedelta(days=dias - 1)).isoformat()
        atual = periodo(ini, hoje.isoformat())
        anterior = periodo((hoje - timedelta(days=2 * dias - 1)).isoformat(), (hoje - timedelta(days=dias)).isoformat())
        ia = [{'recurso': r['recurso'], 'usos': r['usos'], 'erros': r['erros'],
               'tokens': (r['entrada'] or 0) + (r['saida'] or 0)}
              for r in conn.execute("""SELECT recurso, SUM(ok = 1) AS usos, SUM(ok = 0) AS erros, SUM(tokens_entrada) AS entrada, SUM(tokens_saida) AS saida
                                       FROM ia_registro WHERE data >= ? GROUP BY recurso ORDER BY usos DESC""", (ini,))]
        pagantes = conn.execute("SELECT COUNT(*), COALESCE(SUM(valor), 0) FROM assinaturas WHERE status = 'ativa'").fetchone()
        return jsonify({'dias': dias, 'atual': atual, 'anterior': anterior, 'ia': ia,
                        'pagantes': pagantes[0], 'receita_mensal': round(pagantes[1], 2)})
    finally:
        conn.close()
