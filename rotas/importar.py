"""Importar o histórico de treinos de outro app (Strong, Hevy, FitNotes) por CSV.

Ideia do openGym: ler as colunas pelo cabeçalho, não por posição, então cada app é só uma lista de nomes de coluna.
O personal envia o arquivo que o aluno exportou; primeiro vem a prévia (quantos treinos, período, exercícios
reconhecidos) e só depois de confirmar os treinos entram em treinos_concluidos e treino_series, como se o aluno
tivesse registrado no app. Assim a análise, os recordes, o mapa muscular e as sugestões de carga já usam esse histórico.

- Aquecimento fica de fora (distorce carga e sugestão).
- Treino que já existe (mesmo dia e hora e mesmo nome) não entra de novo: dá para importar o mesmo arquivo duas vezes.
- Nomes em inglês dos exercícios mais comuns viram os nomes do catálogo do Pumpo; o resto fica como veio.
"""
import csv
import io
import re
import unicodedata
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

from db import get_db
from rotas.acesso import pode_aluno
from rotas.analise import grupos_exercicios, _norm

importar_bp = Blueprint('importar', __name__)

MAX_BYTES = 5 * 1024 * 1024
MAX_LINHAS = 50000
LB_KG = 0.45359237


def _n(h):
    """Cabeçalho normalizado: minúsculo, sem acento, só letras e números. '#' vira 'no' (Strong: 'Workout #')."""
    h = unicodedata.normalize('NFD', str(h or '')).encode('ascii', 'ignore').decode().lower().replace('#', ' no ')
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', h).split())


# campo -> nomes de coluna aceitos (o primeiro que aparecer no arquivo ganha)
COLUNAS = (
    ('exercicio', ('exercise name', 'exercise title', 'exercise', 'exercicio')),
    ('data', ('date', 'workout date', 'data')),
    ('inicio', ('start time', 'start date')),
    ('fim', ('end time',)),
    ('treino', ('workout name', 'title', 'workout', 'treino')),
    ('peso_kg', ('weight kg',)),
    ('peso_lb', ('weight lbs', 'weight lb')),
    ('peso', ('weight', 'peso', 'carga')),
    ('unidade', ('weight unit', 'unit')),
    ('reps', ('reps', 'repetitions', 'repeticoes')),
    ('dist_km', ('distance km',)),
    ('dist_m', ('distance m', 'distance meters', 'distance metres')),
    ('dist', ('distance',)),
    ('dist_unidade', ('distance unit',)),
    ('segundos', ('seconds', 'duration seconds')),
    ('tempo', ('time',)),
    ('duracao_treino', ('duration',)),
    ('tipo_serie', ('set type',)),
    ('ordem', ('set order', 'set index')),
)


def mapear_cabecalho(cab):
    norm = [_n(h) for h in cab]
    m = {}
    for campo, nomes in COLUNAS:
        for nome in nomes:
            if nome in norm and norm.index(nome) not in m.values():
                m[campo] = norm.index(nome)
                break
    return m


def origem(cab):
    h = {_n(x) for x in cab}
    if 'exercise title' in h and 'set index' in h: return 'Hevy'
    if 'exercise name' in h and 'set order' in h: return 'Strong'
    if 'exercise' in h and ('category' in h or 'weight unit' in h or 'kind' in h): return 'FitNotes'
    return 'CSV'


MESES = {'jan': 1, 'feb': 2, 'fev': 2, 'mar': 3, 'apr': 4, 'abr': 4, 'may': 5, 'mai': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'ago': 8,
         'sep': 9, 'set': 9, 'oct': 10, 'out': 10, 'nov': 11, 'dec': 12, 'dez': 12, 'ene': 1, 'dic': 12, 'janv': 1, 'fevr': 2,
         'avr': 4, 'juin': 6, 'juil': 7, 'aout': 8, 'sept': 9, 'mrz': 3, 'okt': 10, 'mei': 5, 'gen': 1, 'mag': 5, 'giu': 6,
         'lug': 7, 'ott': 10}


def _mes(p):
    k = unicodedata.normalize('NFD', p).encode('ascii', 'ignore').decode().lower().rstrip('.')
    return MESES.get(k) or MESES.get(k[:4]) or MESES.get(k[:3])


def ler_data(v, agora=None):
    """'2020-12-30 18:51:52' · '2024/03/07' · '22 Dec 2025, 08:00' · '21 août 2024, 18:00' · 'Dec 22, 2025' · '07/03/2024 18:00'
    -> datetime (sem segundos), ou None se não for uma data de verdade (nem futura, nem antes de 2000)."""
    s = str(v or '').strip()
    y = mo = d = None
    h = mi = 0
    m = re.match(r'^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[T ](\d{1,2}):(\d{2}))?', s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
        h, mi = int(m[4] or 0), int(m[5] or 0)
    else:
        m = re.match(r'^(\d{1,2})\s+([^\W\d_]{3,})\.?\s+(\d{4})(?:,?\s+(\d{1,2}):(\d{2}))?', s)
        if m and _mes(m[2]):
            y, mo, d, h, mi = int(m[3]), _mes(m[2]), int(m[1]), int(m[4] or 0), int(m[5] or 0)
        else:
            m = re.match(r'^([^\W\d_]{3,})\.?\s+(\d{1,2}),?\s+(\d{4})(?:,?\s+(\d{1,2}):(\d{2}))?', s)
            if m and _mes(m[1]):
                y, mo, d, h, mi = int(m[3]), _mes(m[1]), int(m[2]), int(m[4] or 0), int(m[5] or 0)
            else:
                m = re.match(r'^(\d{1,2})[/.](\d{1,2})[/.](\d{4})(?:[, ]+(\d{1,2}):(\d{2}))?', s)
                if m:  # dia primeiro quando ambíguo (planilha brasileira/europeia)
                    a, b = int(m[1]), int(m[2])
                    d, mo = (a, b) if a > 12 or b <= 12 else (b, a)
                    y, h, mi = int(m[3]), int(m[4] or 0), int(m[5] or 0)
    if y is None:
        return None
    try:
        dt = datetime(y, mo, d, h, mi)
    except ValueError:
        return None
    agora = agora or datetime.now()
    if dt.year < 2000 or dt > agora + timedelta(days=1):
        return None
    return dt


def _num(v):
    s = str(v or '').strip().replace(' ', '')
    if not s:
        return 0.0
    if ',' in s and '.' not in s:
        s = s.replace(',', '.')  # 62,5
    s = s.replace(',', '')
    try:
        x = float(s)
    except ValueError:
        return 0.0
    return x if x == x and abs(x) != float('inf') else 0.0


def _minutos(v):
    s = str(v or '').strip()
    if not s:
        return 0.0
    if ':' in s:
        p = [int(x) if x.isdigit() else 0 for x in s.split(':')]
        seg = p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]
        return seg / 60
    h, m = re.search(r'(\d+)\s*h', s, re.I), re.search(r'(\d+)\s*m', s, re.I)
    if h or m:
        return (int(h[1]) * 60 if h else 0) + (int(m[1]) if m else 0)
    return _num(s) / 60 if _num(s) > 300 else _num(s)  # número solto: segundos se for grande, senão minutos


# Nomes em inglês (Strong, Hevy, FitNotes) -> catálogo do Pumpo. Chave normalizada; sem o equipamento vale como reserva.
NOMES = {
    'bench press barbell': 'Supino reto com barra', 'bench press': 'Supino reto com barra', 'bench press dumbbell': 'Supino reto com halteres',
    'bench press smith machine': 'Supino no Smith', 'incline bench press barbell': 'Supino inclinado com barra', 'incline bench press': 'Supino inclinado com barra',
    'incline bench press dumbbell': 'Supino inclinado com halteres', 'decline bench press barbell': 'Supino declinado com barra',
    'decline bench press dumbbell': 'Supino declinado com halteres', 'chest press machine': 'Supino reto na máquina', 'chest press': 'Supino reto na máquina',
    'incline chest press machine': 'Supino inclinado na máquina', 'chest fly dumbbell': 'Crucifixo reto com halteres', 'chest fly': 'Crucifixo reto com halteres',
    'incline chest fly dumbbell': 'Crucifixo inclinado com halteres', 'chest fly machine': 'Crucifixo na máquina (peck deck)',
    'pec deck machine': 'Crucifixo na máquina (peck deck)', 'pec deck': 'Crucifixo na máquina (peck deck)', 'butterfly pec deck': 'Crucifixo na máquina (peck deck)',
    'cable crossover': 'Crossover polia alta', 'cable fly crossovers': 'Crossover polia alta', 'low cable fly crossovers': 'Crossover polia baixa',
    'push up': 'Flexão de braço', 'push ups': 'Flexão de braço', 'incline push up': 'Flexão de braço inclinada', 'decline push up': 'Flexão de braço declinada',
    'chest dip': 'Paralelas (foco peito)', 'pullover dumbbell': 'Pullover com halter',
    'lat pulldown cable': 'Puxada frontal aberta', 'lat pulldown machine': 'Puxada frontal aberta', 'lat pulldown': 'Puxada frontal aberta',
    'lat pulldown close grip cable': 'Puxada frontal fechada (triângulo)', 'reverse grip lat pulldown cable': 'Puxada supinada',
    'pull up': 'Barra fixa pronada', 'pull ups': 'Barra fixa pronada', 'chin up': 'Barra fixa supinada', 'pull up assisted': 'Barra fixa assistida',
    'assisted pull up': 'Barra fixa assistida', 'bent over row barbell': 'Remada curvada com barra', 'bent over row': 'Remada curvada com barra',
    'barbell row': 'Remada curvada com barra', 'dumbbell row': 'Remada unilateral com halter (serrote)',
    'bent over one arm row dumbbell': 'Remada unilateral com halter (serrote)', 'single arm row dumbbell': 'Remada unilateral com halter (serrote)',
    'seated cable row v grip cable': 'Remada baixa sentada (triângulo)', 'seated row cable': 'Remada baixa sentada (triângulo)', 'seated cable row': 'Remada baixa sentada (triângulo)',
    't bar row': 'Remada cavalinho (T-bar)', 'seated row machine': 'Remada na máquina', 'iso lateral row machine': 'Remada na máquina',
    'upright row barbell': 'Remada alta com barra', 'upright row': 'Remada alta com barra', 'straight arm pulldown cable': 'Pullover na polia',
    'deadlift barbell': 'Levantamento terra', 'deadlift': 'Levantamento terra', 'romanian deadlift barbell': 'Levantamento terra romeno',
    'romanian deadlift': 'Levantamento terra romeno', 'romanian deadlift dumbbell': 'Stiff com halteres', 'back extension': 'Hiperextensão lombar',
    'back extension hyperextension': 'Hiperextensão lombar', 'good morning barbell': 'Good morning', 'good morning': 'Good morning',
    'overhead press barbell': 'Desenvolvimento com barra', 'overhead press': 'Desenvolvimento com barra', 'shoulder press barbell': 'Desenvolvimento com barra',
    'shoulder press dumbbell': 'Desenvolvimento com halteres', 'seated overhead press dumbbell': 'Desenvolvimento com halteres',
    'overhead press dumbbell': 'Desenvolvimento com halteres', 'arnold press dumbbell': 'Desenvolvimento Arnold', 'arnold press': 'Desenvolvimento Arnold',
    'shoulder press machine': 'Desenvolvimento na máquina', 'overhead press smith machine': 'Desenvolvimento no Smith',
    'lateral raise dumbbell': 'Elevação lateral com halteres', 'lateral raise': 'Elevação lateral com halteres', 'lateral raise cable': 'Elevação lateral na polia',
    'lateral raise machine': 'Elevação lateral na máquina', 'front raise dumbbell': 'Elevação frontal com halteres', 'front raise': 'Elevação frontal com halteres',
    'front raise barbell': 'Elevação frontal com barra', 'front raise cable': 'Elevação frontal na polia', 'reverse fly dumbbell': 'Crucifixo inverso com halteres',
    'rear delt reverse fly dumbbell': 'Crucifixo inverso com halteres', 'reverse fly machine': 'Crucifixo inverso na máquina',
    'rear delt reverse fly machine': 'Crucifixo inverso na máquina', 'face pull cable': 'Face pull', 'face pull': 'Face pull',
    'shrug barbell': 'Encolhimento com barra', 'shrug dumbbell': 'Encolhimento com halteres',
    'bicep curl barbell': 'Rosca direta com barra', 'biceps curl barbell': 'Rosca direta com barra', 'barbell curl': 'Rosca direta com barra',
    'ez bar biceps curl': 'Rosca direta barra W', 'bicep curl ez bar': 'Rosca direta barra W', 'bicep curl dumbbell': 'Rosca alternada com halteres',
    'biceps curl dumbbell': 'Rosca alternada com halteres', 'bicep curl': 'Rosca alternada com halteres', 'hammer curl dumbbell': 'Rosca martelo',
    'hammer curl': 'Rosca martelo', 'concentration curl dumbbell': 'Rosca concentrada', 'concentration curl': 'Rosca concentrada',
    'preacher curl barbell': 'Rosca Scott com barra', 'preacher curl': 'Rosca Scott com barra', 'preacher curl machine': 'Rosca Scott na máquina',
    'incline curl dumbbell': 'Rosca inclinada com halteres', 'bicep curl cable': 'Rosca na polia baixa', 'reverse curl barbell': 'Rosca inversa',
    'triceps pushdown cable straight bar': 'Tríceps na polia com barra', 'triceps pushdown': 'Tríceps na polia com barra',
    'triceps pushdown cable': 'Tríceps na polia com barra', 'triceps rope pushdown': 'Tríceps na polia com corda',
    'triceps pushdown rope cable': 'Tríceps na polia com corda', 'skullcrusher barbell': 'Tríceps testa com barra W', 'skullcrusher': 'Tríceps testa com barra W',
    'skull crusher': 'Tríceps testa com barra W', 'skullcrusher dumbbell': 'Tríceps testa com halteres', 'triceps extension dumbbell': 'Tríceps francês com halter',
    'overhead triceps extension dumbbell': 'Tríceps francês com halter', 'overhead triceps extension cable': 'Tríceps francês na polia',
    'triceps extension cable': 'Tríceps francês na polia', 'triceps kickback dumbbell': 'Tríceps coice com halter', 'bench dip': 'Tríceps banco',
    'triceps dip': 'Paralelas (foco tríceps)', 'close grip bench press barbell': 'Supino fechado', 'close grip bench press': 'Supino fechado',
    'single arm triceps pushdown cable': 'Tríceps unilateral na polia', 'wrist curl barbell': 'Rosca de punho', 'wrist curl': 'Rosca de punho',
    'reverse wrist curl barbell': 'Rosca de punho inversa', 'farmers walk': 'Farmer walk', 'farmer walk': 'Farmer walk',
    'squat barbell': 'Agachamento livre', 'squat': 'Agachamento livre', 'back squat': 'Agachamento livre', 'full squat': 'Agachamento livre',
    'front squat barbell': 'Agachamento frontal', 'front squat': 'Agachamento frontal', 'squat smith machine': 'Agachamento no Smith',
    'hack squat machine': 'Agachamento hack', 'hack squat': 'Agachamento hack', 'sumo squat': 'Agachamento sumô', 'goblet squat': 'Agachamento goblet',
    'goblet squat kettlebell': 'Agachamento goblet', 'goblet squat dumbbell': 'Agachamento goblet', 'bulgarian split squat': 'Agachamento búlgaro',
    'bulgarian split squat dumbbell': 'Agachamento búlgaro', 'leg press': 'Leg press 45°', 'leg press machine': 'Leg press 45°',
    'horizontal leg press': 'Leg press horizontal', 'leg extension machine': 'Cadeira extensora', 'leg extension': 'Cadeira extensora',
    'lunge dumbbell': 'Afundo com halteres', 'lunge': 'Afundo com halteres', 'walking lunge': 'Passada (avanço)', 'walking lunge dumbbell': 'Passada (avanço)',
    'step up': 'Subida no banco (step up)', 'sissy squat': 'Sissy squat', 'lying leg curl machine': 'Mesa flexora', 'lying leg curl': 'Mesa flexora',
    'seated leg curl machine': 'Cadeira flexora', 'seated leg curl': 'Cadeira flexora', 'leg curl': 'Mesa flexora',
    'stiff leg deadlift barbell': 'Stiff com barra', 'stiff leg deadlift': 'Stiff com barra', 'sumo deadlift barbell': 'Levantamento terra sumô',
    'sumo deadlift': 'Levantamento terra sumô', 'nordic hamstring curl': 'Nordic curl', 'hip thrust barbell': 'Elevação pélvica (hip thrust)',
    'hip thrust': 'Elevação pélvica (hip thrust)', 'hip thrust smith machine': 'Elevação pélvica no Smith', 'glute bridge': 'Ponte de glúteo',
    'glute kickback cable': 'Glúteo na polia (coice)', 'glute kickback machine': 'Glúteo na máquina (4 apoios)', 'hip abduction machine': 'Cadeira abdutora',
    'hip abductor machine': 'Cadeira abdutora', 'hip adduction machine': 'Cadeira adutora', 'hip adductor machine': 'Cadeira adutora',
    'standing calf raise machine': 'Panturrilha em pé na máquina', 'standing calf raise': 'Panturrilha em pé na máquina', 'calf raise': 'Panturrilha em pé na máquina',
    'seated calf raise machine': 'Panturrilha sentado', 'seated calf raise': 'Panturrilha sentado', 'calf press on leg press': 'Panturrilha no leg press',
    'calf press machine': 'Panturrilha no leg press', 'crunch': 'Abdominal supra', 'crunch machine': 'Abdominal na máquina', 'cable crunch': 'Abdominal na polia (crunch)',
    'hanging leg raise': 'Elevação de pernas na barra', 'leg raise': 'Elevação de pernas no banco', 'lying leg raise': 'Elevação de pernas no banco',
    'plank': 'Prancha frontal', 'side plank': 'Prancha lateral', 'bicycle crunch': 'Abdominal bicicleta', 'russian twist': 'Russian twist',
    'ab wheel': 'Roda abdominal', 'dead bug': 'Dead bug', 'pallof press': 'Pallof press', 'sit up': 'Abdominal supra',
    'running treadmill': 'Esteira (corrida)', 'treadmill': 'Esteira (corrida)', 'walking treadmill': 'Esteira (caminhada)', 'running': 'Corrida ao ar livre',
    'walking': 'Caminhada ao ar livre', 'cycling': 'Ciclismo', 'stationary bike': 'Bicicleta ergométrica', 'cycling indoor': 'Bicicleta ergométrica',
    'elliptical trainer': 'Transport (elíptico)', 'elliptical': 'Transport (elíptico)', 'stair machine': 'Escada (stairmaster)', 'stair climber': 'Escada (stairmaster)',
    'stairmaster': 'Escada (stairmaster)',
    # FitNotes
    'flat barbell bench press': 'Supino reto com barra', 'flat dumbbell bench press': 'Supino reto com halteres',
    'incline barbell bench press': 'Supino inclinado com barra', 'incline dumbbell bench press': 'Supino inclinado com halteres',
    'decline barbell bench press': 'Supino declinado com barra', 'flat dumbbell fly': 'Crucifixo reto com halteres', 'incline dumbbell fly': 'Crucifixo inclinado com halteres',
    'barbell squat': 'Agachamento livre', 'barbell front squat': 'Agachamento frontal', 'romanian deadlift': 'Levantamento terra romeno',
    'stiff legged deadlift': 'Stiff com barra', 'overhead press': 'Desenvolvimento com barra', 'seated dumbbell press': 'Desenvolvimento com halteres',
    'lateral dumbbell raise': 'Elevação lateral com halteres', 'front dumbbell raise': 'Elevação frontal com halteres', 'barbell curl': 'Rosca direta com barra',
    'dumbbell curl': 'Rosca alternada com halteres', 'ez bar curl': 'Rosca direta barra W', 'ez bar preacher curl': 'Rosca Scott com barra',
    'rope push down': 'Tríceps na polia com corda', 'v bar push down': 'Tríceps na polia com barra', 'ez bar skullcrusher': 'Tríceps testa com barra W',
    'seated cable row': 'Remada baixa sentada (triângulo)', 'one arm dumbbell row': 'Remada unilateral com halter (serrote)',
    'leg extension machine': 'Cadeira extensora', 'lying leg curl machine': 'Mesa flexora', 'seated leg curl machine': 'Cadeira flexora',
    'standing calf raise machine': 'Panturrilha em pé na máquina', 'seated calf raise machine': 'Panturrilha sentado', 'barbell hip thrust': 'Elevação pélvica (hip thrust)',
    'barbell shrug': 'Encolhimento com barra', 'dumbbell shrug': 'Encolhimento com halteres', 'cable crunch': 'Abdominal na polia (crunch)', 'rowing machine': 'Remo ergômetro', 'rowing': 'Remo ergômetro', 'jump rope': 'Pular corda', 'swimming': 'Natação',
}
CARDIO = {'Esteira (caminhada)', 'Esteira (corrida)', 'Esteira inclinada', 'Bicicleta ergométrica', 'Transport (elíptico)', 'Escada (stairmaster)',
          'Remo ergômetro', 'Pular corda', 'Corrida ao ar livre', 'Caminhada ao ar livre', 'Natação', 'Ciclismo', 'HIIT na bike'}


def limpar_texto(v, tamanho=120):
    """Nome que veio do arquivo: sem caracteres de controle, sem < > (nada de HTML, mesmo que a tela já escape)
    e sem =, +, @ no começo (para não virar fórmula se um dia for parar numa planilha)."""
    v = re.sub(r'[\x00-\x1f\x7f<>]', '', str(v or ''))
    v = re.sub(r'\s+', ' ', v).strip().lstrip('=+@').strip()
    return v[:tamanho]


def nome_pumpo(nome):
    """Nome do exercício no catálogo do Pumpo, ou o original se não reconhecer. Devolve (nome, reconhecido)."""
    original = limpar_texto(nome)
    if _norm(original) in grupos_exercicios():
        return original, True
    k = _n(original)
    if k in NOMES:
        return NOMES[k], True
    base = _n(re.sub(r'\(.*?\)', '', original))
    if base in NOMES:
        return NOMES[base], True
    return original, False


def ler_csv(texto, agora=None):
    try:
        return _ler_csv(texto, agora)
    except csv.Error:
        return {'erro': 'O arquivo tem uma linha quebrada ou grande demais. Exporte de novo pelo app, sem editar.'}


def _ler_csv(texto, agora=None):
    """CSV -> {'origem', 'treinos': [{'data', 'nome', 'duracao', 'series': [...]}], 'aquecimentos', 'ignoradas', 'reconhecidos', 'nao_reconhecidos'}."""
    texto = texto.lstrip('﻿')
    primeira = texto.split('\n', 1)[0]
    sep = ';' if primeira.count(';') > primeira.count(',') else ','
    linhas = csv.reader(io.StringIO(texto), delimiter=sep)
    cab = next(linhas, None)
    if not cab:
        return {'erro': 'Arquivo vazio.'}
    m = mapear_cabecalho(cab)
    if 'exercicio' not in m or ('data' not in m and 'inicio' not in m):
        return {'erro': 'Não reconheci as colunas. Exporte o CSV pelo Strong, Hevy ou FitNotes, sem editar o arquivo.'}
    fonte = origem(cab)
    col_data = 'data' if 'data' in m else 'inicio'
    cel = lambda r, c: r[m[c]].strip() if c in m and m[c] < len(r) else ''
    treinos, aquec, ignoradas, reconhecidos, nao_reconhecidos, cache = {}, 0, 0, set(), set(), {}
    for i, r in enumerate(linhas):
        if i >= MAX_LINHAS:
            break
        if not r or not any(x.strip() for x in r):
            continue
        quando = ler_data(cel(r, col_data), agora)
        nome_orig = cel(r, 'exercicio')
        if not quando or not limpar_texto(nome_orig):
            ignoradas += 1
            continue
        if re.search(r'rest', cel(r, 'ordem'), re.I):  # Strong: linha do cronômetro de descanso, não é série
            continue
        if re.search(r'warm', cel(r, 'tipo_serie'), re.I):
            aquec += 1
            continue
        if nome_orig not in cache:
            cache[nome_orig] = nome_pumpo(nome_orig)
        nome, ok = cache[nome_orig]
        (reconhecidos if ok else nao_reconhecidos).add(nome)
        # carga em kg
        if cel(r, 'peso_kg'):
            carga = _num(cel(r, 'peso_kg'))
        elif cel(r, 'peso_lb'):
            carga = _num(cel(r, 'peso_lb')) * LB_KG
        else:
            carga = _num(cel(r, 'peso'))
            if re.match(r'lb', cel(r, 'unidade'), re.I):
                carga *= LB_KG
        reps = int(_num(cel(r, 'reps')))
        km = _num(cel(r, 'dist_km')) or _num(cel(r, 'dist_m')) / 1000 or _num(cel(r, 'dist')) * {'m': .001, 'mi': 1.609344, 'km': 1}.get(cel(r, 'dist_unidade').lower(), 1)
        minutos = _num(cel(r, 'segundos')) / 60 if cel(r, 'segundos') else _minutos(cel(r, 'tempo'))
        if not (0 <= carga <= 1000 and 0 <= reps <= 500 and 0 <= km <= 300 and 0 <= minutos <= 600):
            ignoradas += 1
            continue
        # cardio: do catálogo, ou exercício desconhecido com distância; prancha e outros só de tempo viram isometria
        if nome in CARDIO or (not ok and reps <= 0 and km > 0):
            if not (km or minutos):
                ignoradas += 1
                continue
            serie = {'exercicio': nome, 'tipo': 'cardio', 'carga': 0, 'reps': 0, 'duracao': round(minutos, 1), 'distancia': round(km, 2)}
        elif reps > 0:
            serie = {'exercicio': nome, 'tipo': 'forca', 'carga': round(carga, 2), 'reps': reps}
        elif minutos > 0:  # prancha e outras isometrias: segundos em duracao
            serie = {'exercicio': nome, 'tipo': 'tempo', 'carga': round(carga, 2), 'reps': 0, 'duracao': round(minutos * 60)}
        else:
            ignoradas += 1
            continue
        nome_treino = limpar_texto(cel(r, 'treino')) or 'Treino importado'
        chave = (quando.strftime('%Y-%m-%d %H:%M'), nome_treino)
        t = treinos.setdefault(chave, {'data': chave[0], 'nome': nome_treino, 'duracao': 0, 'series': []})
        t['series'].append(serie)
        if not t['duracao']:
            if 'fim' in m and cel(r, 'fim'):
                fim = ler_data(cel(r, 'fim'), agora)
                if fim and fim > quando:
                    t['duracao'] = min(600, round((fim - quando).total_seconds() / 60))
            elif cel(r, 'duracao_treino'):
                t['duracao'] = min(600, round(_minutos(cel(r, 'duracao_treino'))))
    lista = sorted(treinos.values(), key=lambda t: t['data'])
    return {'origem': fonte, 'treinos': lista, 'aquecimentos': aquec, 'ignoradas': ignoradas,
            'reconhecidos': sorted(reconhecidos), 'nao_reconhecidos': sorted(nao_reconhecidos)}


@importar_bp.route('/api/org/importar_treinos/<int:aluno_id>', methods=['POST'])
def importar_treinos(aluno_id):
    conn = get_db()
    try:
        if not pode_aluno(conn, aluno_id, 'treino'):
            return jsonify({'erro': 'Aluno não encontrado.'}), 404
        data = request.get_json(silent=True) or {}
        texto = data.get('csv')
        if not isinstance(texto, str) or not texto.strip():
            return jsonify({'erro': 'Envie o arquivo CSV.'}), 400
        if len(texto.encode('utf-8', 'ignore')) > MAX_BYTES:
            return jsonify({'erro': 'Arquivo grande demais (máximo 5 MB).'}), 400
        lido = ler_csv(texto)
        if lido.get('erro'):
            return jsonify(lido), 400
        existentes = {(r['data'], r['treino_nome']) for r in conn.execute(
            "SELECT data, treino_nome FROM treinos_concluidos WHERE aluno_id = ?", (aluno_id,))}
        novos = [t for t in lido['treinos'] if (t['data'], t['nome']) not in existentes]
        resumo = {
            'origem': lido['origem'], 'treinos': len(novos), 'repetidos': len(lido['treinos']) - len(novos),
            'series': sum(len(t['series']) for t in novos), 'aquecimentos': lido['aquecimentos'], 'ignoradas': lido['ignoradas'],
            'de': novos[0]['data'][:10] if novos else None, 'ate': novos[-1]['data'][:10] if novos else None,
            'exercicios': len({s['exercicio'] for t in novos for s in t['series']}),
            'nao_reconhecidos': sorted({s['exercicio'] for t in novos for s in t['series']} & set(lido['nao_reconhecidos']))[:30],
        }
        if not data.get('confirmar'):
            return jsonify(resumo)
        for t in novos:
            volume = sum(s['carga'] * s['reps'] for s in t['series'])
            cid = conn.execute("""INSERT INTO treinos_concluidos (aluno_id, data, treino_nome, status, duracao, volume_total)
                                  VALUES (?, ?, ?, 'Concluído', ?, ?)""", (aluno_id, t['data'], t['nome'], t['duracao'], round(volume, 1))).lastrowid
            ordem = {}
            for s in t['series']:
                ordem[s['exercicio']] = ordem.get(s['exercicio'], 0) + 1
                conn.execute("""INSERT INTO treino_series (aluno_id, concluido_id, data, exercicio, serie, carga, reps, tipo, duracao, distancia)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                             (aluno_id, cid, t['data'], s['exercicio'], ordem[s['exercicio']], s['carga'], s['reps'], s['tipo'],
                              s.get('duracao'), s.get('distancia')))
        conn.commit()
        resumo['importado'] = True
        return jsonify(resumo)
    finally:
        conn.close()
