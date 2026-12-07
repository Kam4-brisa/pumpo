"""Arquivos para buscadores e IAs: robots.txt, sitemap.xml, llms.txt, llms-full.txt, IndexNow e favicon.
Nas páginas públicas: cabeçalho Link (RFC 8288) apontando para llms.txt, sitemap e a versão em markdown,
e markdown para agentes (pedido com Accept: text/markdown devolve a página em markdown; navegador continua com HTML).

O domínio sai da própria requisição (request.url_root), então vale para qualquer endereço em que o Pumpo rodar."""
import json
import os
import re
import threading
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

from flask import Blueprint, Response, current_app, redirect, request, send_from_directory

from rotas.comparar import CONCORRENTES
from traducao import IDIOMAS as IDIOMAS_SITE, PAGINAS, caminho_no_idioma

seo_bp = Blueprint('seo', __name__)

PASTA_TEXTOS = Path(__file__).resolve().parent.parent / 'dados' / 'seo'
# páginas com versão em cada idioma (traducao.PAGINAS e as comparações) e as que ficam só em português
TRADUZIDAS = (*PAGINAS, *(f'/comparar/{s}' for s in CONCORRENTES))
SO_PT = ('/termos', '/privacidade')
# o que não é página de vitrine: painel, API, app do aluno
PRIVADAS = ('/api/', '/aluno/', '/meu', '/entrar', '/org_', '/admin', '/app', '/treino', '/corrida', '/evolucao', '/calculadoras',
            '/agenda', '/perfil', '/assinatura', '/diario', '/feedbacks', '/sair', '/logout', '/auth/', '/webhook/',
            '/esqueci', '/redefinir', '/login/2fa')
ROBOS_IA = ('GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-SearchBot', 'Claude-User', 'anthropic-ai', 'PerplexityBot',
            'Google-Extended', 'Applebot-Extended', 'CCBot', 'Bytespider', 'meta-externalagent')


def raiz():
    return request.url_root.rstrip('/')


@seo_bp.route('/robots.txt')
def robots():
    bloqueios = '\n'.join(f'Disallow: {p}' for p in PRIVADAS)
    grupos = [f'User-agent: *\nAllow: /\n{bloqueios}']
    # robôs de IA: mesma regra, escrita por nome para deixar claro que são bem-vindos na vitrine
    grupos += [f'User-agent: {r}\nAllow: /\nAllow: /llms.txt\nAllow: /llms-full.txt\n{bloqueios}' for r in ROBOS_IA]
    corpo = '\n\n'.join(grupos) + f'\n\nSitemap: {raiz()}/sitemap.xml\n'
    return Response(corpo, mimetype='text/plain')


@seo_bp.route('/sitemap.xml')
def sitemap():
    # sem <lastmod>: a data de hoje em tudo faz o Google ignorar o campo
    base = raiz()
    urls = []
    for caminho in TRADUZIDAS:
        alternativas = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{base}{caminho_no_idioma(caminho, l)}"/>' for l in IDIOMAS_SITE)
        alternativas += f'<xhtml:link rel="alternate" hreflang="x-default" href="{base}{caminho}"/>'
        prioridade = '1.0' if caminho == '/' else '0.8' if caminho in ('/tour', '/cadastro') else '0.6'
        for l in IDIOMAS_SITE:
            urls.append(f'<url><loc>{base}{caminho_no_idioma(caminho, l)}</loc><priority>{prioridade}</priority>{alternativas}</url>')
    urls += [f'<url><loc>{base}{c}</loc><priority>0.3</priority></url>' for c in SO_PT]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
           + ''.join(urls) + '</urlset>')
    return Response(xml, mimetype='application/xml')


def texto_seo(nome):
    """dados/seo/<nome>-<idioma>.md com {b} (raiz do site) e {p} (raiz no idioma: /en, /es...)."""
    lang = request.environ.get('pumpo.lang', 'pt')
    arq = PASTA_TEXTOS / f'{nome}-{lang}.md'
    if not arq.exists():
        lang, arq = 'pt', PASTA_TEXTOS / f'{nome}-pt.md'
    b = raiz()
    p = b + (f'/{lang}' if lang != 'pt' else '')
    return lang, arq.read_text(encoding='utf-8').replace('{b}', b).replace('{p}', p)


@seo_bp.route('/llms.txt')
def llms():
    lang, corpo = texto_seo('llms')
    outros = '\n'.join(f'- [{v["nome"]}]({raiz()}{caminho_no_idioma("/", l)}llms.txt)'
                       for l, v in IDIOMAS_SITE.items() if l != lang)
    completo = f'{raiz()}{caminho_no_idioma("/", lang)}llms-full.txt'
    corpo = corpo.rstrip() + (f'\n\n## Optional\n- [llms-full.txt]({completo}): this file, the pricing and every public page in markdown, in one file'
                              f'\n\n## Languages\n{outros}\n')
    return Response(corpo, content_type='text/plain; charset=utf-8')


_llms_full = {}


@seo_bp.route('/llms-full.txt')
def llms_full():
    """Tudo num arquivo só para agentes: o llms.txt, os planos e cada página pública em markdown, no idioma pedido.
    Montado pelas próprias páginas (mesmo texto do site) e guardado em memória até o próximo deploy."""
    lang = request.environ.get('pumpo.lang', 'pt')
    chave = (lang, raiz())
    if chave not in _llms_full:
        partes = [texto_seo('llms')[1].rstrip(), texto_seo('pricing')[1].rstrip()]
        cliente = current_app.test_client()
        for caminho in TRADUZIDAS:
            r = cliente.get(caminho_no_idioma(caminho, lang), base_url=raiz(), headers={'Accept': 'text/markdown', 'X-Pumpo-Interno': '1'})
            if r.status_code == 200 and r.mimetype == 'text/markdown':
                partes.append(f"<!-- {raiz()}{caminho_no_idioma(caminho, lang)} -->\n" + r.get_data(as_text=True).strip())
        _llms_full[chave] = '\n\n---\n\n'.join(partes) + '\n'
    return Response(_llms_full[chave], content_type='text/plain; charset=utf-8')


# IndexNow (Bing, Yandex, Seznam, Naver...): avisa na hora que as páginas mudaram. A chave é pública por definição.
INDEXNOW_CHAVE = 'cc893b81751f3e7ff70ed4931cb2692c'
_indexnow_avisado = False


@seo_bp.route(f'/{INDEXNOW_CHAVE}.txt')
def indexnow_chave():
    return Response(INDEXNOW_CHAVE, mimetype='text/plain')


def avisar_indexnow():
    """Registrar em app.before_request: na 1ª visita depois de subir (um deploy novo), manda a lista de páginas
    públicas ao IndexNow em segundo plano. Fora de produção (localhost) não faz nada."""
    global _indexnow_avisado
    if _indexnow_avisado:
        return
    _indexnow_avisado = True
    base = raiz()
    host = request.host.split(':')[0]
    if current_app.testing or current_app.debug or host in ('localhost', '127.0.0.1') or host.endswith(('.localhost', '.test')):
        return
    principal = os.environ.get('DOMINIO_PRINCIPAL', '').strip().lower()
    if principal and host != principal:  # visita pelo endereço antigo: espera uma no principal
        _indexnow_avisado = False
        return
    urls = [f'{base}{caminho_no_idioma(c, l)}' for c in TRADUZIDAS for l in IDIOMAS_SITE] + [f'{base}{c}' for c in SO_PT]
    corpo = json.dumps({'host': host, 'key': INDEXNOW_CHAVE, 'keyLocation': f'{base}/{INDEXNOW_CHAVE}.txt', 'urlList': urls[:10000]}).encode()

    def mandar():
        try:
            urllib.request.urlopen(urllib.request.Request('https://api.indexnow.org/indexnow', data=corpo,
                                                          headers={'Content-Type': 'application/json; charset=utf-8'}), timeout=20)
        except Exception as e:
            print('IndexNow:', e)
    threading.Thread(target=mandar, daemon=True).start()


def dominio_principal():
    """Registrar em app.before_request. Com DOMINIO_PRINCIPAL definido (ex.: pumpo.app), a vitrine (páginas públicas,
    sitemap, llms e pricing) acessada por outro endereço vai com 301 para o domínio principal: o Google e as IAs passam
    a citar só ele. Painel, app do aluno, API e webhooks continuam respondendo no endereço antigo (o APK já instalado
    e o webhook do Asaas apontam para ele)."""
    principal = os.environ.get('DOMINIO_PRINCIPAL', '').strip().lower()
    host = request.host.split(':')[0].lower()
    if not principal or host == principal or host in ('localhost', '127.0.0.1'):
        return None
    lang = request.environ.get('pumpo.lang', 'pt')
    caminho = request.path
    if publica(caminho) or caminho in ('/sitemap.xml', '/llms.txt', '/llms-full.txt', '/pricing.md'):
        destino = f'https://{principal}' + (caminho_no_idioma(caminho, lang) if caminho != '/sitemap.xml' else caminho)
        if request.query_string:
            destino += '?' + request.query_string.decode('utf-8', 'ignore')
        return redirect(destino, 301)
    return None


@seo_bp.route('/pricing.md')
def pricing():
    """Planos em markdown puro: agentes de IA comparam preço sem abrir a página."""
    return Response(texto_seo('pricing')[1], content_type='text/markdown; charset=utf-8')


@seo_bp.route('/googleb28ecc6d8863228d.html')
def google_search_console():
    """Verificação do pumpo.app no Google Search Console (arquivo HTML). Não apagar: o Google confere de tempos em tempos."""
    return Response('google-site-verification: googleb28ecc6d8863228d.html', content_type='text/html; charset=utf-8')


@seo_bp.route('/favicon.ico')
def favicon():
    return send_from_directory(current_app.static_folder, 'icones/favicon-48.png', mimetype='image/png', max_age=86400 * 30)


def publica(caminho):
    return caminho in TRADUZIDAS or caminho in SO_PT


class _ParaMarkdown(HTMLParser):
    """HTML da página -> markdown: título, descrição e o conteúdo do <main> (sem menus, scripts, ícones e formulários)."""
    PULAR = {'script', 'style', 'noscript', 'svg', 'template', 'form', 'button', 'select', 'video', 'audio', 'iframe', 'nav'}
    BLOCOS = {'p', 'div', 'section', 'article', 'header', 'footer', 'ul', 'ol', 'table', 'tr', 'blockquote', 'figure', 'details', 'summary'}
    VAZIAS = {'br', 'img', 'hr', 'input', 'meta', 'link', 'source', 'wbr', 'area', 'col', 'embed', 'param', 'track'}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.saida, self.pilha, self.pular = base, [], [], 0
        self.titulo, self.descricao, self.no_titulo, self.no_main, self.link = '', '', False, False, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta' and a.get('name') == 'description':
            self.descricao = a.get('content') or ''
        if tag == 'title':
            self.no_titulo = True
        if tag == 'main':
            self.no_main = True
        if tag in self.VAZIAS:
            if tag == 'br' and self.no_main and not self.pular:
                self.saida.append('\n')
            return
        oculto = tag in self.PULAR or a.get('aria-hidden') == 'true' or 'hidden' in a
        self.pilha.append((tag, oculto))
        if oculto:
            self.pular += 1
        if self.pular or not self.no_main:
            return
        if re.fullmatch(r'h[1-6]', tag):
            self.saida.append('\n\n' + '#' * int(tag[1]) + ' ')
        elif tag == 'li':
            self.saida.append('\n- ')
        elif tag in self.BLOCOS:
            self.saida.append('\n\n')
        elif tag in ('strong', 'b'):
            self.saida.append('**')
        elif tag == 'a' and a.get('href') and not a['href'].startswith(('#', 'javascript:')):
            self.link = urljoin(self.base, a['href'])
            self.saida.append('[')
        elif tag in ('td', 'th'):
            self.saida.append(' | ')

    def handle_endtag(self, tag):
        if tag == 'title':
            self.no_titulo = False
        if tag in self.VAZIAS:
            return
        while self.pilha:  # HTML real nem sempre fecha tudo: fecha até a tag certa
            t, oculto = self.pilha.pop()
            if oculto:
                self.pular -= 1
            if t == tag:
                break
        if tag == 'main':
            self.no_main = False
        if self.pular or not self.no_main:
            return
        if tag in ('strong', 'b'):
            self.saida.append('**')
        elif tag == 'a' and self.link:
            self.saida.append(f']({self.link})')
            self.link = None
        elif re.fullmatch(r'h[1-6]', tag) or tag in self.BLOCOS:
            self.saida.append('\n\n')

    def handle_data(self, data):
        if self.no_titulo:
            self.titulo += data
        elif self.no_main and not self.pular:
            self.saida.append(re.sub(r'\s+', ' ', data))

    def markdown(self):
        corpo = ''.join(self.saida)
        corpo = re.sub(r'\*\*\s*\*\*|\[\s*\]\([^)]*\)', '', corpo)  # negrito e link vazios (ícones)
        corpo = re.sub(r'[ \t]+\n', '\n', re.sub(r'\n[ \t]+', '\n', corpo))
        corpo = re.sub(r'\n-\s*(?=\n)', '', corpo)  # item de lista vazio
        corpo = re.sub(r'\n{3,}', '\n\n', corpo).strip()
        descricao = self.descricao.strip()
        return f"# {self.titulo.strip()}\n\n" + (f"> {descricao}\n\n" if descricao else '') + corpo + '\n'


def html_para_markdown(html, base):
    p = _ParaMarkdown(base)
    p.feed(html)
    p.close()
    return p.markdown()


def descoberta(resp):
    """Registrar em app.after_request (junto de marcar_privadas, para rodar depois da tradução da página).
    Páginas públicas: cabeçalho Link para agentes e markdown quando o pedido prefere text/markdown."""
    if not publica(request.path) or resp.status_code != 200 or resp.direct_passthrough or resp.mimetype != 'text/html':
        return resp
    resp.vary.add('Accept')
    base, lang = raiz(), request.environ.get('pumpo.lang', 'pt')
    resp.headers.add('Link', f'<{base}{caminho_no_idioma(request.path, lang)}>; rel="alternate"; type="text/markdown"')
    resp.headers.add('Link', f'<{base}{caminho_no_idioma("/", lang)}llms.txt>; rel="describedby"; type="text/plain"')
    resp.headers.add('Link', f'<{base}{caminho_no_idioma("/", lang)}llms-full.txt>; rel="describedby"; type="text/plain"; title="Full"')
    resp.headers.add('Link', f'<{base}/sitemap.xml>; rel="sitemap"; type="application/xml"')
    resp.headers.add('Link', f'<{base}/pricing.md>; rel="describedby"; type="text/markdown"; title="Pricing"')
    # só quem pede text/markdown pelo nome: "*/*" (curl, prévia de link do WhatsApp, vários robôs) continua com HTML
    pedidos = dict(request.accept_mimetypes)
    if pedidos.get('text/markdown') and pedidos['text/markdown'] >= pedidos.get('text/html', 0):
        md = html_para_markdown(resp.get_data(as_text=True), base + caminho_no_idioma(request.path, lang))
        resp.set_data(md)
        resp.headers['Content-Type'] = 'text/markdown; charset=utf-8'
        resp.headers['x-markdown-tokens'] = str(len(md) // 4)  # estimativa: ~4 caracteres por token
    return resp


def marcar_privadas(resp):
    """Registrar em app.after_request: páginas fora da vitrine não entram no Google."""
    if request.path.startswith(PRIVADAS) and resp.mimetype == 'text/html':
        resp.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return resp
