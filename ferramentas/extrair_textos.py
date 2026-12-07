"""Extrai os textos em português das telas (templates, JS e mensagens da API) para static/i18n/pt.json.

Uso: python ferramentas/extrair_textos.py
Depois traduza as chaves novas em static/i18n/<idioma>.json (valores vazios = falta traduzir).
Trechos com ${...} viram {0}, {1}... e são traduzidos como padrão pelo static/js/i18n.js."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / 'static' / 'i18n'
IDIOMAS = ('en', 'es', 'zh', 'hi', 'ar', 'fr', 'bn', 'ru', 'id', 'de', 'ja')  # mesma lista do traducao.py, menos o pt
ATRIBUTOS = {'placeholder', 'title', 'aria-label', 'alt', 'data-tip'}
IGNORAR_TEMPLATES = {'legal.html', '_seo.html'}  # texto jurídico e metadados de buscador: não traduzir

# palavras minúsculas que aparecem sozinhas na tela (o filtro abaixo as confundiria com código)
PALAVRAS_SOLTAS = {'refeições', 'alunos', 'anos', 'cadastrar', 'colher', 'controlador', 'despesas', 'essencial', 'fatia', 'operador', 'receitas', 'saldo', 'treinos', 'unidade', 'seg', '/mês', '/ano', 'até', 'dias', 'semanas', 'meses', 'hoje', 'ontem', 'de', 'e', 'ou'}

textos = set()
# só letras soltas, que o filtro de parece_texto descartaria: macros no cabeçalho da refeição (index.html) e no app do aluno (aluno.js)
textos.update({'P {0} · C {1} · G {2}', 'P {0} g · C {1} g · G {2} g'})


def normalizar(t):
    return re.sub(r'\s+', ' ', t).strip()


def parece_texto(t):
    """Filtra código, classes CSS, URLs e afins; fica só o que é texto de gente."""
    t = normalizar(t)
    if t in PALAVRAS_SOLTAS:
        return True
    if len(t) < 2 or len(t) > 400 or not re.search(r'[A-Za-zÀ-ÿ]{2}', t):
        return False
    if '${' in t or '||' in t or '&&' in t or re.search(r'\s\?$|^[A-Z][a-z]+[A-Z]\w*$', t):
        return False
    if re.search(r'https?://|www\.|\.(js|css|png|jpg|svg|json|html)\b|^[#./]|=>|===|\(\)|;\s*$|^\w+\(|--|\{\{|\{%|\{#', t):
        return False
    frase = re.fullmatch(r'(\d+ )?[a-z]{2,}( [a-z]+)+', t) is not None  # "nunca registrou treino", "1 mensalidade atrasada"
    if not frase and re.fullmatch(r'[a-z0-9_\-:. ]+', t) and not re.search(r'[à-ÿ]', t):
        return False  # tudo minúsculo sem acento: classe, id, chave
    if t in PALAVRAS_SOLTAS:
        return True
    if re.fullmatch(r'[\w\-]+', t) and not t[0].isupper():
        return False
    if re.search(r'\b(px|rem|rgba?|var\(|flex|grid|none|solid|auto)\b', t) and not re.search(r'[à-ÿ]', t):
        return False
    return True


def adicionar(t):
    t = normalizar(t.replace('\\n', ' ').replace('\\t', ' '))
    t = re.sub(r'^[\s•·|:–—\-]+|[\s•·|–—\-]+$', '', t)  # separadores soltos nas pontas
    if parece_texto(t):
        textos.add(t)


def de_template_literal(corpo):
    """Texto de `...` (com as interpolações já trocadas por \x00): tira as tags e vira padrão com {n}."""
    for trecho in re.split(r'<[^>]*>', corpo):
        n = [0]

        def marcador(_):
            n[0] += 1
            return '{%d}' % (n[0] - 1)
        trecho = re.sub('\x00', marcador, trecho)
        if trecho.strip() and not re.fullmatch(r'[\s{}\d]*', trecho):
            adicionar(trecho)
    for attr in re.findall(r'(?:placeholder|title|aria-label|alt)="([^"$\x00]+)"', corpo):
        adicionar(attr)


def de_string(s):
    s = s.replace("\\'", "'").replace('\\"', '"').replace('\\n', ' ')
    if '<' in s:
        de_template_literal(s)
    else:
        adicionar(s)


def de_js(codigo):
    """Lê o JS caractere a caractere: strings, template literals (com ${...} aninhados, que são lidos de novo) e comentários."""
    i, n = 0, len(codigo)
    ultimo = ''  # último caractere relevante, para saber se "/" abre regex

    def ler_template(i):
        """i aponta depois da crase. Devolve (texto com \x00 no lugar das interpolações, fim)."""
        texto = []
        while i < n:
            c = codigo[i]
            if c == '\\':
                texto.append(codigo[i:i + 2]); i += 2; continue
            if c == '`':
                return ''.join(texto), i + 1
            if c == '$' and codigo[i + 1:i + 2] == '{':
                prof, j = 1, i + 2
                while j < n and prof:
                    d = codigo[j]
                    if d in '\'"':
                        j = pular_string(j)
                        continue
                    if d == '`':
                        _, j = ler_template(j + 1)
                        continue
                    prof += d == '{'
                    prof -= d == '}'
                    j += 1
                de_js(codigo[i + 2:j - 1])
                texto.append('\x00'); i = j; continue
            texto.append(c); i += 1
        return ''.join(texto), i

    def pular_string(i):
        q, j = codigo[i], i + 1
        while j < n and codigo[j] != q and codigo[j] != '\n':
            j += 2 if codigo[j] == '\\' else 1
        return j + 1

    while i < n:
        c = codigo[i]
        if codigo.startswith('//', i):
            i = codigo.find('\n', i); i = n if i < 0 else i; continue
        if codigo.startswith('/*', i):
            i = codigo.find('*/', i + 2); i = n if i < 0 else i + 2; continue
        if c in '\'"':
            j = pular_string(i)
            de_string(codigo[i + 1:j - 1]); i = j; ultimo = 'x'; continue
        if c == '`':
            corpo, i = ler_template(i + 1)
            de_template_literal(corpo); ultimo = 'x'; continue
        if c == '/' and (ultimo == '' or ultimo in '(,=:[!&|?{};+-*%<>~^'):
            j = i + 1; classe = False  # regex literal: pula até a barra final
            while j < n and codigo[j] != '\n':
                d = codigo[j]
                if d == '\\': j += 2; continue
                if d == '[': classe = True
                elif d == ']': classe = False
                elif d == '/' and not classe: break
                j += 1
            i = j + 1; ultimo = 'x'; continue
        if not c.isspace():
            ultimo = c
        i += 1


class LeitorHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.em = []
        self.script = []

    def handle_starttag(self, tag, attrs):
        if tag not in ('br', 'img', 'input', 'meta', 'link', 'hr', 'source'):
            # dados estruturados (JSON-LD) são para buscadores, não texto de tela
            self.em.append('ld+json' if tag == 'script' and dict(attrs).get('type') == 'application/ld+json' else tag)
        for k, v in attrs:
            if v and (k in ATRIBUTOS or (k == 'content' and dict(attrs).get('name') in ('description',))
                      or (k == 'value' and dict(attrs).get('type') in ('button', 'submit'))):
                if '{{' not in v:
                    adicionar(v)

    def handle_endtag(self, tag):
        if tag == 'script' and self.em and self.em[-1] == 'ld+json':
            self.em.pop()
            return
        while self.em and self.em.pop() != tag:
            pass

    def handle_data(self, data):
        if self.em and self.em[-1] == 'script':
            self.script.append(data)
        elif self.em and self.em[-1] in ('style', 'ld+json'):
            return
        else:
            # {{ variavel }} no meio do texto: vira padrão
            n = [0]

            def marcador(_):
                n[0] += 1
                return '{%d}' % (n[0] - 1)
            limpo = re.sub(r'\{\{.*?\}\}', marcador, data)
            limpo = re.sub(r'\{%.*?%\}', ' ', limpo)
            adicionar(limpo)


for arq in sorted((RAIZ / 'templates').glob('*.html')):
    if arq.name in IGNORAR_TEMPLATES:
        continue
    html = arq.read_text(encoding='utf-8')
    # data-i18n: a frase inteira é uma chave, cada elemento filho vira {n} (ver traduzirBloco no i18n.js)
    for m in re.finditer(r'<(\w+)\b[^>]*?\sdata-i18n(?:[\s=][^>]*)?>(.*?)</\1>', html, flags=re.S):
        filhos = [0]

        def filho(_):
            filhos[0] += 1
            return '{%d}' % (filhos[0] - 1)
        adicionar(re.sub(r'<(\w+)[^>]*>.*?</\1>', filho, m.group(2), flags=re.S))
    leitor = LeitorHTML()
    leitor.feed(html)
    de_js('\n'.join(leitor.script))

# títulos e descrições para buscadores ({% set seo_titulo = "..." ~ c.nome ~ "..." %}): o servidor traduz (traducao.py)
for arq in sorted((RAIZ / 'templates').glob('*.html')):
    if arq.name in IGNORAR_TEMPLATES:
        continue
    for m in re.finditer(r'set seo_(?:titulo|desc) = (.+?)\s*-?%\}', arq.read_text(encoding='utf-8')):
        partes = re.split(r'\s*~\s*', m.group(1))
        if all(re.fullmatch(r'"[^"]*"|[\w.]+', x) for x in partes) and any(x.startswith('"') for x in partes):
            n = iter(range(10))
            adicionar(''.join(x[1:-1] if x.startswith('"') else '{%d}' % next(n) for x in partes))
# _seo.html: perguntas e respostas do JSON-LD, nomes dos planos e texto da imagem de prévia
_seo = (RAIZ / 'templates' / '_seo.html').read_text(encoding='utf-8')
for m in re.finditer(r'"(?:name|text|description)": "([^"]+)"', _seo):
    adicionar(m.group(1))
for m in re.finditer(r'property="og:image:alt" content="([^"{]+)"', _seo):
    adicionar(m.group(1))

for arq in sorted((RAIZ / 'static' / 'js').glob('*.js')):
    if arq.name != 'i18n.js':
        de_js(arq.read_text(encoding='utf-8'))

# mensagens que a API devolve e o front mostra
for arq in [RAIZ / 'app.py', RAIZ / 'limite.py', *sorted((RAIZ / 'rotas').glob('*.py'))]:
    codigo = arq.read_text(encoding='utf-8')
    for m in re.finditer(r'["\'](?:erro|msg|mensagem|aviso|texto|titulo|motivo)["\']\s*:\s*f?(["\'])(.+?)\1', codigo):
        n = iter(range(10))
        adicionar(re.sub(r'\{[^}]*\}', lambda _: '{%d}' % next(n), m.group(2)))
    for m in re.finditer(r'return\s+f?"([^"]{6,})",\s*4\d\d', codigo):
        adicionar(m.group(1))

# textos das páginas de comparação (ficam em dados Python, não no template)
import ast

# nomes dos exercícios do relógio (dados Python que o app do aluno e o painel mostram)
_tipos = ast.literal_eval(re.search(r'^TIPOS = (\{.*?\n\})\n', (RAIZ / 'rotas' / 'saude.py').read_text(encoding='utf-8'), re.S | re.M).group(1))
for v in _tipos.values():
    adicionar(v)
_cmp = ast.literal_eval(re.search(r'CONCORRENTES = (\{.*?\n\})\n', (RAIZ / 'rotas' / 'comparar.py').read_text(encoding='utf-8'), re.S).group(1))
def _textos_cmp(v):
    if isinstance(v, str):
        if not v.startswith('http'): adicionar(v)
    elif isinstance(v, (list, tuple)):
        for x in v: _textos_cmp(x)
    elif isinstance(v, dict):
        for x in v.values(): _textos_cmp(x)
_textos_cmp(_cmp)

# medidas caseiras (dados/medidas.json): o nome sozinho, "fatia (25 g)" no seletor do editor e "2 fatias (50 g)" no app do aluno.
# Entram direto, sem o filtro de parece_texto (são palavras soltas em minúsculas).
_med = json.loads((RAIZ / 'dados' / 'medidas.json').read_text(encoding='utf-8'))
for _s, _p in _med['plural'].items():
    for _m in (_s, _p):
        textos.update({_m, f'{_m} ({{0}} g)', f'{{0}} {_m} ({{1}} g)'})

SAIDA.mkdir(parents=True, exist_ok=True)
ordenados = sorted(textos)
(SAIDA / 'pt.json').write_text(json.dumps(ordenados, ensure_ascii=False, indent=0), encoding='utf-8')
for idioma in IDIOMAS:
    arq = SAIDA / f'{idioma}.json'
    atual = json.loads(arq.read_text(encoding='utf-8')) if arq.exists() else {}
    novo = {t: atual.get(t, '') for t in ordenados}
    arq.write_text(json.dumps(novo, ensure_ascii=False, indent=0, sort_keys=True), encoding='utf-8')
    faltam = sum(1 for v in novo.values() if not v)
    print(f'{idioma}: {len(novo)} textos, {faltam} sem tradução')
