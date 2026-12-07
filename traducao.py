"""Páginas públicas traduzidas no servidor, para buscadores e IAs (que não rodam JavaScript).

Cada idioma tem o seu endereço: /en/, /en/tour, /es/comparar/mfit... O português fica sem prefixo.
O HTML é montado em português, como sempre, e depois traduzido aqui com os mesmos dicionários do
static/js/i18n.js (static/i18n/<idioma>.json) e as mesmas regras: texto como chave, padrões com {0},
frases com data-i18n, preços em R$ convertidos e prints/vídeos da pasta do idioma.

As telas internas (painel, app do aluno) continuam traduzidas no navegador pelo i18n.js."""
import json
import re
from functools import lru_cache
from html import escape
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# código: nome no seletor, locale, og:locale, direção do texto, moeda (código, cotação por R$ 1, arredondamento, formato)
IDIOMAS = {
    'pt': {'nome': 'Português', 'locale': 'pt-BR', 'og': 'pt_BR'},
    'en': {'nome': 'English', 'locale': 'en-US', 'og': 'en_US', 'moeda': ('USD', 0.19, 1, '${}')},
    'es': {'nome': 'Español', 'locale': 'es-ES', 'og': 'es_ES', 'moeda': ('EUR', 0.17, 1, '{} €')},
    'zh': {'nome': '中文', 'locale': 'zh-CN', 'og': 'zh_CN', 'moeda': ('CNY', 1.35, 1, '¥{}')},
    'hi': {'nome': 'हिन्दी', 'locale': 'hi-IN', 'og': 'hi_IN', 'moeda': ('INR', 16, 10, '₹{}')},
    'ar': {'nome': 'العربية', 'locale': 'ar', 'og': 'ar_AR', 'dir': 'rtl', 'moeda': ('USD', 0.19, 1, '{} US$')},
    'fr': {'nome': 'Français', 'locale': 'fr-FR', 'og': 'fr_FR', 'moeda': ('EUR', 0.17, 1, '{} €')},
    'bn': {'nome': 'বাংলা', 'locale': 'bn-BD', 'og': 'bn_BD', 'moeda': ('BDT', 22, 10, '৳{}')},
    'ru': {'nome': 'Русский', 'locale': 'ru-RU', 'og': 'ru_RU', 'moeda': ('RUB', 15, 10, '{} ₽')},
    'id': {'nome': 'Bahasa Indonesia', 'locale': 'id-ID', 'og': 'id_ID', 'moeda': ('IDR', 3000, 1000, 'Rp {}')},
    'de': {'nome': 'Deutsch', 'locale': 'de-DE', 'og': 'de_DE', 'moeda': ('EUR', 0.17, 1, '{} €')},
    'ja': {'nome': '日本語', 'locale': 'ja-JP', 'og': 'ja_JP', 'moeda': ('JPY', 27, 100, '￥{}')},
}
# separador de milhar de cada idioma (o padrão é a vírgula)
MILHAR = {'es': '.', 'id': '.', 'de': '.', 'fr': ' ', 'ru': ' '}
# prints e vídeos de cada idioma ficam em static/landing/<idioma>/ e static/video/<idioma>/ (pt na raiz);
# arquivo que o idioma ainda não tem cai no do inglês (ver Tradutor.midia_url)
IDIOMAS_MIDIA = tuple(IDIOMAS)

# páginas com versão em cada idioma (termos e privacidade ficam só em português)
PAGINAS = ('/', '/tour', '/cadastro', '/comparar', '/app-para-personal-trainer', '/app-para-nutricionista',
           '/calculadora/gasto-calorico', '/calculadora/gordura-corporal', '/guias/como-montar-plano-alimentar', '/guias/ficha-de-treino-abc')


def pagina_traduzivel(caminho):
    return caminho in PAGINAS or caminho.startswith('/comparar/')


def caminho_no_idioma(caminho, lang):
    """'/tour' -> '/en/tour'; '/' -> '/en/'. Português fica sem prefixo."""
    if lang == 'pt':
        return caminho
    return f'/{lang}/' if caminho == '/' else f'/{lang}{caminho}'


def midia_do_idioma(lang):
    return lang if lang in IDIOMAS_MIDIA else 'en'


class PrefixoIdioma:
    """Middleware WSGI: /en/tour vira /tour com environ['pumpo.lang'] = 'en'. As rotas não mudam."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        m = re.match(r'^/([a-z]{2})(/.*)?$', environ.get('PATH_INFO', ''))
        if m and m.group(1) in IDIOMAS and m.group(1) != 'pt':
            resto = m.group(2) or '/'
            if pagina_traduzivel(resto) or resto in ('/llms.txt', '/llms-full.txt', '/pricing.md'):
                environ['PATH_INFO'] = resto
                environ['pumpo.lang'] = m.group(1)
        return self.wsgi_app(environ, start_response)


# ---------- dicionário e tradução de um texto (mesmas regras do t() do static/js/i18n.js) ----------

@lru_cache(maxsize=None)
def dicionario(lang):
    arq = RAIZ / 'static' / 'i18n' / f'{lang}.json'
    try:
        dic = {k: v for k, v in json.loads(arq.read_text(encoding='utf-8')).items() if v}
    except (OSError, ValueError):
        dic = {}
    padroes = []
    for k, v in dic.items():
        if not re.search(r'\{\d\}', k):
            continue
        ordem, partes = [], []
        for p in re.split(r'(\{\d\})', k):
            mm = re.fullmatch(r'\{(\d)\}', p)
            if mm:
                ordem.append(int(mm.group(1)))
                partes.append('(.+?)')
            else:
                partes.append(re.escape(p))
        padroes.append((re.compile('^' + ''.join(partes) + '$', re.S), ordem, v, len(re.sub(r'\{\d\}', '', k))))
    padroes.sort(key=lambda p: -p[3])
    return dic, padroes


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


def formatar_moeda(valor, lang):
    cod, taxa, passo, modelo = IDIOMAS[lang]['moeda']
    v = round(valor * taxa / passo) * passo
    return modelo.format(f'{v:,}'.replace(',', MILHAR.get(lang, ',')))


def converter_valores(s, lang):
    if 'moeda' not in IDIOMAS[lang] or 'R$' not in s:
        return s

    def troca(m):
        inteiro, dec, mil = m.group(1), m.group(2), m.group(3)
        n = (int(inteiro.replace('.', '')) + (int(dec) / 100 if dec else 0)) * (1000 if mil else 1)
        return formatar_moeda(n, lang)
    s = re.sub(r'R\$\s?(\d{1,3}(?:\.\d{3})*|\d+)(?:,(\d{1,2}))?\b([Kk])?', troca, s)
    return s.replace('R$', IDIOMAS[lang]['moeda'][3].replace('{}', '').strip())


PONTAS = re.compile(r'^([\s•·|:–—\-✓✔🔥💧🎯⏳🏆💤😴📝📏⚡🛒💊⏰]*)(.*?)([\s•·|:–—\-!.✓✔]*)$', re.S)


def t(texto, lang):
    if lang == 'pt' or not texto:
        return texto
    dic, padroes = dicionario(lang)
    chave = norm(texto)
    if not chave:
        return texto
    trad = dic.get(chave)
    if not trad:
        m = PONTAS.match(chave)
        if m and m.group(2) and m.group(2) in dic:
            trad = m.group(1) + dic[m.group(2)] + m.group(3)
    if not trad:
        for re_p, ordem, modelo, _ in padroes:
            m = re_p.match(chave)
            if m:
                trad = re.sub(r'\{(\d)\}', lambda x: m.group(ordem.index(int(x.group(1))) + 1) if int(x.group(1)) in ordem else '', modelo)
                break
    if not trad:
        return converter_valores(texto, lang)
    ini = re.match(r'^\s*', texto).group(0)
    fim = re.search(r'\s*$', texto).group(0)
    return converter_valores(ini + trad + fim, lang)


# ---------- árvore HTML mínima: lê, traduz e escreve de volta sem mexer no resto ----------

VAZIAS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
PULAR = {'script', 'style', 'noscript', 'textarea', 'code', 'pre'}
ATRIBUTOS = ('placeholder', 'title', 'aria-label', 'alt', 'data-tip')
META_TRADUZIR = {'description', 'og:title', 'og:description', 'twitter:title', 'twitter:description', 'og:image:alt'}


class El:
    __slots__ = ('tag', 'attrs', 'filhos', 'bruto', 'fecha', 'mudou')

    def __init__(self, tag, attrs, bruto):
        self.tag, self.attrs, self.bruto = tag, attrs, bruto
        self.filhos, self.fecha, self.mudou = [], False, False

    def get(self, nome):
        for k, v in self.attrs:
            if k == nome:
                return v
        return None

    def tem(self, nome):
        """Atributo presente, com ou sem valor (data-i18n, data-no-i18n...)."""
        return any(k == nome for k, _ in self.attrs)

    def set(self, nome, valor):
        for i, (k, v) in enumerate(self.attrs):
            if k == nome:
                if v != valor:
                    self.attrs[i] = (k, valor)
                    self.mudou = True
                return
        self.attrs.append((nome, valor))
        self.mudou = True

    def abertura(self):
        if not self.mudou:
            return self.bruto
        partes = ''.join(f' {k}' if v is None else f' {k}="{escape(v, quote=True)}"' for k, v in self.attrs)
        return f'<{self.tag}{partes}{" /" if self.bruto.rstrip().endswith("/>") else ""}>'


class Texto:
    __slots__ = ('valor', 'cru')

    def __init__(self, valor, cru):
        self.valor, self.cru = valor, cru  # cru: conteúdo de script/style, sai sem escapar


class Bruto:
    __slots__ = ('valor',)

    def __init__(self, valor):
        self.valor = valor


class Leitor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = El('#doc', [], '')
        self.pilha = [self.raiz]

    def handle_starttag(self, tag, attrs):
        el = El(tag, list(attrs), self.get_starttag_text())
        self.pilha[-1].filhos.append(el)
        if tag not in VAZIAS:
            self.pilha.append(el)

    def handle_startendtag(self, tag, attrs):
        self.pilha[-1].filhos.append(El(tag, list(attrs), self.get_starttag_text()))

    def handle_endtag(self, tag):
        for i in range(len(self.pilha) - 1, 0, -1):
            if self.pilha[i].tag == tag:
                self.pilha[i].fecha = True
                del self.pilha[i:]
                return
        self.pilha[-1].filhos.append(Bruto(f'</{tag}>'))

    def handle_data(self, data):
        self.pilha[-1].filhos.append(Texto(data, self.pilha[-1].tag in ('script', 'style')))

    def handle_comment(self, data):
        self.pilha[-1].filhos.append(Bruto(f'<!--{data}-->'))

    def handle_decl(self, decl):
        self.pilha[-1].filhos.append(Bruto(f'<!{decl}>'))

    def handle_pi(self, data):
        self.pilha[-1].filhos.append(Bruto(f'<?{data}>'))

    def unknown_decl(self, data):
        self.pilha[-1].filhos.append(Bruto(f'<![{data}]>'))


def escrever(no, saida):
    if isinstance(no, Texto):
        saida.append(no.valor if no.cru else escape(no.valor, quote=False))
    elif isinstance(no, Bruto):
        saida.append(no.valor)
    else:
        if no.tag != '#doc':
            saida.append(no.abertura())
        for f in no.filhos:
            escrever(f, saida)
        if no.fecha:
            saida.append(f'</{no.tag}>')


def html_de(no):
    saida = []
    escrever(no, saida)
    return ''.join(saida)


class Tradutor:
    def __init__(self, lang):
        self.lang = lang
        self.midia = midia_do_idioma(lang)

    def link(self, href):
        """Links para páginas públicas continuam no idioma: /tour -> /en/tour, /#planos -> /en/#planos."""
        if not href or not href.startswith('/') or href.startswith('//'):
            return href
        caminho, sep, resto = re.match(r'^([^?#]*)([?#]?)(.*)$', href).groups()
        if not pagina_traduzivel(caminho or '/'):
            return href
        return caminho_no_idioma(caminho or '/', self.lang) + sep + resto

    def midia_url(self, v, pasta):
        """/static/landing/x.webp -> /static/landing/en/x.webp (o mesmo para /static/video/ nos vídeos marcados)."""
        if re.search(rf'/static/{pasta}/(?:{"|".join(IDIOMAS_MIDIA)})/', v):
            return v
        m = re.search(rf'/static/{pasta}/([^?#\s]+)', v)
        for lang in (self.midia, 'en'):
            if m and (RAIZ / 'static' / pasta / lang / m.group(1)).exists():
                return v.replace(f'/static/{pasta}/', f'/static/{pasta}/{lang}/')
        return v

    def bloco(self, el):
        """data-i18n: a frase inteira com os elementos filhos virando {0}, {1}..."""
        filhos, partes = [], []
        for c in el.filhos:
            if isinstance(c, El):
                partes.append('{%d}' % len(filhos))
                filhos.append(c)
            elif isinstance(c, Texto):
                partes.append(c.valor)
        trad = dicionario(self.lang)[0].get(norm(''.join(partes)))
        if not trad:
            return False
        novos = []
        for p in re.split(r'(\{\d\})', trad):
            if not p:
                continue
            m = re.fullmatch(r'\{(\d)\}', p)
            if m and int(m.group(1)) < len(filhos):
                novos.append(filhos[int(m.group(1))])
            else:
                novos.append(Texto(converter_valores(p, self.lang), False))
        el.filhos = novos
        for f in filhos:
            self.no(f)
        return True

    def no(self, el, dentro_video=False):
        if el.tem('data-no-i18n'):
            return
        tag = el.tag
        dentro_video = dentro_video or (tag == 'video' and el.tem('data-video-i18n'))
        for a in ATRIBUTOS:
            v = el.get(a)
            if v:
                el.set(a, t(v, self.lang))
        if tag == 'input' and (el.get('type') or '') in ('button', 'submit') and el.get('value'):
            el.set('value', t(el.get('value'), self.lang))
        if tag == 'a':
            href = el.get('href')
            if href:
                el.set('href', self.link(href))
        for a in ('src', 'srcset', 'poster', 'href'):
            v = el.get(a)
            if not v or (a == 'href' and tag != 'link'):
                continue
            if '/static/landing/' in v:
                el.set(a, self.midia_url(v, 'landing'))
            if dentro_video and a in ('src', 'poster') and '/static/video/' in v and self.midia != 'pt':
                el.set(a, self.midia_url(v, 'video'))
        if tag == 'textarea' or tag in PULAR:
            return
        if el.tem('data-i18n') and self.bloco(el):
            return
        for f in el.filhos:
            if isinstance(f, Texto):
                f.valor = t(f.valor, self.lang)
            elif isinstance(f, El):
                self.no(f, dentro_video)

    def cabeca(self, head):
        for el in head.filhos:
            if not isinstance(el, El):
                continue
            if el.tag == 'title':
                for f in el.filhos:
                    if isinstance(f, Texto):
                        f.valor = t(f.valor, self.lang)
            elif el.tag == 'meta':
                chave = el.get('name') or el.get('property')
                if chave in META_TRADUZIR and el.get('content'):
                    el.set('content', t(el.get('content'), self.lang))
                elif chave == 'og:locale':
                    el.set('content', IDIOMAS[self.lang]['og'])
            elif el.tag == 'link' and el.get('rel') == 'preload' and '/static/landing/' in (el.get('href') or ''):
                el.set('href', self.midia_url(el.get('href'), 'landing'))
            elif el.tag == 'script' and el.get('type') == 'application/ld+json':
                for f in el.filhos:
                    if isinstance(f, Texto) and f.valor.strip():
                        f.valor = self.json_ld(f.valor)

    def json_ld(self, texto):
        try:
            dados = json.loads(texto)
        except ValueError:
            return texto

        def andar(v, chave=None):
            if isinstance(v, dict):
                return {k: andar(x, k) for k, x in v.items()}
            if isinstance(v, list):
                return [andar(x, chave) for x in v]
            if isinstance(v, str) and chave in ('name', 'text', 'description'):
                return t(v, self.lang)
            return v
        dados = andar(dados)
        if isinstance(dados, dict):
            for item in dados.get('@graph', []):
                if item.get('@type') == 'WebSite':
                    item['inLanguage'] = IDIOMAS[self.lang]['locale']
        return json.dumps(dados, ensure_ascii=False).replace('</', '<\\/')

    def documento(self, html):
        leitor = Leitor()
        leitor.feed(html)
        leitor.close()
        for el in leitor.raiz.filhos:
            if isinstance(el, El) and el.tag == 'html':
                el.set('lang', IDIOMAS[self.lang]['locale'])
                if IDIOMAS[self.lang].get('dir'):
                    el.set('dir', IDIOMAS[self.lang]['dir'])
                el.set('data-i18n-servidor', self.lang)
                for parte in el.filhos:
                    if isinstance(parte, El) and parte.tag == 'head':
                        self.cabeca(parte)
                    elif isinstance(parte, El) and parte.tag == 'body':
                        self.no(parte)
        return html_de(leitor.raiz)


@lru_cache(maxsize=64)  # a mesma página (mesmo HTML) não é traduzida duas vezes
def traduzir_html(html, lang):
    if lang not in IDIOMAS or lang == 'pt':
        return html
    return Tradutor(lang).documento(html)
