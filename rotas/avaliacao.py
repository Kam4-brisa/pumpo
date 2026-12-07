"""Cálculos da avaliação física. Ficam no servidor: a página só manda as medidas e recebe o resultado."""
from flask import Blueprint, jsonify, request

from db import get_db
from rotas.acesso import contexto

avaliacao_bp = Blueprint('avaliacao', __name__)


def _num(d, chave, minimo, maximo):
    try:
        v = float(str(d.get(chave, '')).replace(',', '.'))
    except ValueError:
        raise ValueError(chave)
    if not minimo <= v <= maximo:
        raise ValueError(chave)
    return v


def _masc(d):
    return str(d.get('sexo', 'M')).upper() != 'F'


def _faixa(valor, faixas):
    for limite, rotulo in faixas:
        if valor < limite:
            return rotulo
    return faixas[-1][1]


def calc_bf(d):
    peso, idade = _num(d, 'peso', 20, 400), _num(d, 'idade', 10, 110)
    soma = sum(_num(d, k, 1, 80) for k in ('d1', 'd2', 'd3'))
    if _masc(d):  # Pollock 3 dobras: peitoral, abdominal, coxa
        dens = 1.10938 - 0.0008267 * soma + 0.0000016 * soma ** 2 - 0.0002574 * idade
        faixas = [(6, 'Essencial'), (14, 'Atleta'), (18, 'Fitness'), (25, 'Média'), (999, 'Alta')]
    else:         # tríceps, supra-ilíaca, coxa
        dens = 1.0994921 - 0.0009929 * soma + 0.0000023 * soma ** 2 - 0.0001392 * idade
        faixas = [(14, 'Essencial'), (21, 'Atleta'), (25, 'Fitness'), (32, 'Média'), (999, 'Alta')]
    bf = round(495 / dens - 450, 1)  # Siri
    if not 1 < bf < 70:
        raise ValueError('d1')
    return {'valor': bf, 'classe': _faixa(bf, faixas),
            'massa_gorda': round(peso * bf / 100, 1), 'massa_magra': round(peso * (1 - bf / 100), 1)}


def calc_imc(d):
    peso, alt = _num(d, 'peso', 20, 400), _num(d, 'altura', 100, 250) / 100
    imc = round(peso / alt ** 2, 1)
    classe = _faixa(imc, [(18.5, 'Abaixo do peso'), (25, 'Peso normal'), (30, 'Sobrepeso'),
                          (35, 'Obesidade grau I'), (40, 'Obesidade grau II'), (999, 'Obesidade grau III')])
    return {'valor': imc, 'classe': classe,
            'peso_min': round(18.5 * alt ** 2, 1), 'peso_max': round(24.9 * alt ** 2, 1)}


FATORES = {'1.2', '1.375', '1.55', '1.725', '1.9'}


def calc_tmb(d):
    peso, alt, idade = _num(d, 'peso', 20, 400), _num(d, 'altura', 100, 250), _num(d, 'idade', 10, 110)
    fator = str(d.get('atividade', '1.55'))
    if fator not in FATORES:
        raise ValueError('atividade')
    tmb = round(10 * peso + 6.25 * alt - 5 * idade + (5 if _masc(d) else -161))  # Mifflin-St Jeor
    tmd = round(tmb * float(fator))
    return {'valor': tmd, 'tmb': tmb, 'atividade': tmd - tmb,
            'emagrecer': round(tmd * 0.8), 'ganhar': round(tmd * 1.1)}


def calc_vo2(d):
    peso, idade, fc = _num(d, 'peso', 20, 400), _num(d, 'idade', 10, 110), _num(d, 'fc', 40, 230)
    tempo = _num(d, 'minutos', 5, 60) + _num(d, 'segundos', 0, 59) / 60
    # Rockport, 1 milha caminhando (peso em libras)
    v = round(132.853 - 0.0769 * peso * 2.20462 - 0.3877 * idade + 6.315 * (1 if _masc(d) else 0)
              - 3.2649 * tempo - 0.1565 * fc, 1)
    if not 5 < v < 95:
        raise ValueError('minutos')
    return {'valor': v, 'classe': _faixa(v, [(30, 'Fraco'), (40, 'Regular'), (50, 'Bom'), (999, 'Excelente')])}


def calc_zona(d):
    idade, rep, intens = _num(d, 'idade', 10, 110), _num(d, 'fc_repouso', 30, 120), _num(d, 'intensidade', 30, 100)
    reserva = 220 - idade - rep
    if reserva <= 0:
        raise ValueError('fc_repouso')
    bpm = lambda p: round(rep + reserva * p / 100)  # Karvonen
    zonas = [{'de': a, 'ate': b, 'min': bpm(a), 'max': bpm(b)} for a, b in ((50, 60), (60, 70), (70, 80), (80, 90), (90, 100))]
    return {'valor': bpm(intens), 'intensidade': intens, 'zonas': zonas}


def calc_rm(d):
    carga, reps = _num(d, 'carga', 1, 600), _num(d, 'reps', 1, 12)
    # média de Epley e Brzycki: as duas erram pouco até ~10 repetições
    rm = round((carga * (1 + reps / 30) + carga * 36 / (37 - reps)) / 2, 1)
    reps_em = lambda p: max(1, round(37 - 36 * p / 100))  # Brzycki invertida: quantas reps cabem naquele %
    tabela = [{'pct': p, 'carga': round(rm * p / 100 * 2) / 2, 'reps': reps_em(p)} for p in (100, 95, 90, 85, 80, 75, 70, 65, 60)]
    return {'valor': rm, 'tabela': tabela}


def calc_cintura(d):
    cintura, quadril, alt = _num(d, 'cintura', 40, 250), _num(d, 'quadril', 50, 250), _num(d, 'altura', 100, 250)
    rcq, rce = round(cintura / quadril, 2), round(cintura / alt, 2)
    corte = 0.90 if _masc(d) else 0.85  # OMS
    return {'valor': rce, 'classe': _faixa(rce, [(0.4, 'Abaixo'), (0.5, 'Saudável'), (0.6, 'Risco aumentado'), (999, 'Risco alto')]),
            'rcq': rcq, 'rcq_classe': 'Risco aumentado' if rcq >= corte else 'Saudável', 'rcq_corte': corte,
            'cintura_max': round(alt * 0.5)}


PROTEINA = {'manter': (1.2, 1.6), 'hipertrofia': (1.6, 2.2), 'emagrecer': (1.8, 2.4), 'idoso': (1.2, 1.5)}


def calc_proteina(d):
    peso = _num(d, 'peso', 20, 400)
    faixa = PROTEINA.get(d.get('objetivo'))
    if not faixa:
        raise ValueError('objetivo')
    refeicoes = int(_num(d, 'refeicoes', 2, 8))
    minimo, maximo = round(peso * faixa[0]), round(peso * faixa[1])
    media = (minimo + maximo) / 2
    return {'valor': round(media), 'min': minimo, 'max': maximo, 'g_kg': faixa,
            'por_refeicao': round(media / refeicoes), 'refeicoes': refeicoes, 'kcal': round(media * 4)}


TESTES = {'bf': calc_bf, 'imc': calc_imc, 'tmb': calc_tmb, 'vo2': calc_vo2, 'zona': calc_zona,
          'rm': calc_rm, 'cintura': calc_cintura, 'proteina': calc_proteina}


# Calculadoras abertas no site (páginas /calculadora/...): só estas. 1RM, zonas de FC, proteína e VO₂ ficam para quem tem conta.
PUBLICOS = {'tmb', 'imc', 'bf', 'cintura'}


@avaliacao_bp.route('/api/public/calcular', methods=['POST'])
def calcular_publico():
    """Mesmas contas do painel, para as calculadoras públicas. O limite por IP de /api/public/ vale aqui (limite.py)."""
    d = request.get_json(silent=True) or {}
    fn = TESTES.get(d.get('teste')) if d.get('teste') in PUBLICOS else None
    if not fn:
        return jsonify({'erro': 'Teste desconhecido.'}), 400
    try:
        return jsonify(fn(d))
    except ValueError as e:
        return jsonify({'erro': 'Confira os valores informados.', 'campo': str(e)}), 400


@avaliacao_bp.route('/api/avaliacao/calcular', methods=['POST'])
def calcular():
    conn = get_db()
    ctx = contexto(conn)
    conn.close()
    if not ctx:
        return jsonify({'erro': 'Acesso negado.'}), 403
    d = request.get_json(silent=True) or {}
    fn = TESTES.get(d.get('teste'))
    if not fn:
        return jsonify({'erro': 'Teste desconhecido.'}), 400
    try:
        return jsonify(fn(d))
    except ValueError as e:
        return jsonify({'erro': 'Confira os valores informados.', 'campo': str(e)}), 400
