"""Conta de nutrição sem IA: base de alimentos (TACO + medidas caseiras + alimentos do personal),
macros de cada item, ajuste de quantidades para bater uma meta e substituições equivalentes.
A IA escolhe alimentos; os números sempre saem daqui."""
import re
import unicodedata

from flask import Blueprint, jsonify, request, session

from db import get_db
from rotas.acesso import contexto, pode_area

nutri_bp = Blueprint('nutri', __name__)


def sem_acento(s):
    return unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().lower()


def palavras(s):
    return [w for w in re.findall(r'[a-z0-9]+', sem_acento(s)) if len(w) > 1 and w not in {'de', 'da', 'do', 'com', 'em', 'e', 'a', 'o', 'tipo'}]


def base_alimentos(conn, dono_ids):
    """nome -> dados do alimento. dono_ids: ids cujos alimentos próprios entram, além da base pública."""
    from rotas.org import medidas_caseiras  # evita import circular
    dono_ids = [d for d in dono_ids if d]
    filtro = "owner_id IS NULL" + (f" OR owner_id IN ({','.join('?' * len(dono_ids))})" if dono_ids else "")
    med = medidas_caseiras()['alimentos']
    base = {}
    for r in conn.execute(f"SELECT nome, p, c, g, kcal, fibras, unidade, porcao, grupo, owner_id FROM alimentos WHERE {filtro}", dono_ids):
        base[r['nome']] = {
            'nome': r['nome'], 'p': r['p'] or 0, 'c': r['c'] or 0, 'g': r['g'] or 0, 'kcal': r['kcal'] or 0,
            'fibras': r['fibras'] or 0, 'unidade': r['unidade'] or 'g', 'porcao': r['porcao'] or 100,
            'grupo': r['grupo'] or ('Meus alimentos' if r['owner_id'] else ''),
            'medidas': [] if r['owner_id'] else med.get(r['nome'], []),
        }
    return base


def base_do_profissional(conn):
    ctx = contexto(conn)
    if not ctx or not pode_area(ctx, 'dieta'):
        return None
    return base_alimentos(conn, [session.get('user_id'), ctx['org_id']])


def plural(medida):
    from rotas.org import medidas_caseiras
    return medidas_caseiras()['plural'].get(medida, medida)


def item(base, nome, qtd, medida=''):
    """Macros de uma linha da dieta. medida '' = unidade base do alimento (g, ml ou a do cadastro)."""
    a = base.get(nome)
    qtd = max(float(qtd or 0), 0)
    r = {'nome': nome, 'qtd': qtd, 'medida': medida or '', 'gramas': None, 'kcal': 0, 'p': 0, 'c': 0, 'g': 0, 'f': 0}
    if not a:
        return r
    m = next((x for x in a['medidas'] if x['nome'] == medida), None) if medida else None
    if m:
        r['gramas'] = qtd * m['g']
        fator = r['gramas'] / (a['porcao'] or 100)
        r['rotulo'] = medida if qtd <= 1 else plural(medida)
    else:
        r['medida'] = ''
        fator = qtd / (a['porcao'] or 100)
        if a['unidade'] in ('g', 'ml'):
            r['gramas'] = qtd
        r['rotulo'] = a['unidade']
    for k, campo in (('kcal', 'kcal'), ('p', 'p'), ('c', 'c'), ('g', 'g'), ('f', 'fibras')):
        r[k] = a[campo] * fator
    return r


def totais(itens):
    t = {'kcal': 0, 'p': 0, 'c': 0, 'g': 0, 'f': 0}
    for i in itens:
        for k in t:
            t[k] += i[k]
    return {k: round(v, 1) for k, v in t.items()}


def arredondar(qtd, medida, unidade):
    if medida:  # 1, 1.5, 2...
        return max(0.5, round(qtd * 2) / 2)
    if unidade in ('g', 'ml'):
        passo = 1 if qtd < 20 else 5
        return max(passo, round(qtd / passo) * passo)
    return max(0.5, round(qtd * 2) / 2)


def eh_proteico(a):
    return a['kcal'] > 0 and a['p'] * 4 / a['kcal'] >= 0.35


def ajustar(base, refeicoes, meta_kcal=None, meta_p=None):
    """Escala as quantidades para chegar perto da meta. Com meta de proteína, os alimentos proteicos
    e os demais ganham fatores diferentes (duas equações, duas incógnitas)."""
    linhas = [(ri, ai, ali) for ri, ref in enumerate(refeicoes) for ai, ali in enumerate(ref.get('alimentos') or []) if ali.get('nome') in base]
    atual = [item(base, ali['nome'], ali.get('quantidade'), ali.get('medida')) for _, _, ali in linhas]
    kp = sum(i['kcal'] for i, (_, _, a) in zip(atual, linhas) if eh_proteico(base[a['nome']]))
    ko = sum(i['kcal'] for i, (_, _, a) in zip(atual, linhas) if not eh_proteico(base[a['nome']]))
    pp = sum(i['p'] for i, (_, _, a) in zip(atual, linhas) if eh_proteico(base[a['nome']]))
    po = sum(i['p'] for i, (_, _, a) in zip(atual, linhas) if not eh_proteico(base[a['nome']]))
    fp = fo = 1.0
    if meta_kcal and meta_p and kp and ko:
        det = pp * ko - po * kp
        if abs(det) > 1e-6:
            fp = (meta_p * ko - po * meta_kcal) / det
            fo = (pp * meta_kcal - kp * meta_p) / det
        if not (0.2 <= fp <= 4 and 0.2 <= fo <= 4):
            fp = fo = meta_kcal / (kp + ko)
    elif meta_kcal and (kp + ko):
        fp = fo = meta_kcal / (kp + ko)
    elif meta_p and (pp + po):
        fp = fo = meta_p / (pp + po)
    fp, fo = min(max(fp, 0.2), 4), min(max(fo, 0.2), 4)
    for (ri, ai, ali), atual_i in zip(linhas, atual):
        a = base[ali['nome']]
        nova = arredondar(float(ali.get('quantidade') or 0) * (fp if eh_proteico(a) else fo), atual_i['medida'], a['unidade'])
        ali['quantidade'] = str(int(nova) if float(nova).is_integer() else nova)
        ali['medida'] = atual_i['medida']
    return refeicoes


def completar(base, refeicoes):
    """Preenche rótulo, gramas e macros de cada alimento (formato salvo e lido pelo app do aluno)."""
    tudo = []
    for ref in refeicoes:
        for ali in ref.get('alimentos') or []:
            i = item(base, ali.get('nome'), ali.get('quantidade'), ali.get('medida'))
            tudo.append(i)
            ali.update({'unidade': i.get('rotulo', ali.get('unidade', 'g')), 'medida': i['medida'],
                        'gramas': round(i['gramas']) if i['gramas'] is not None else None,
                        'calorias': round(i['kcal']), 'proteina': round(i['p'], 1),
                        'carboidrato': round(i['c'], 1), 'gordura': round(i['g'], 1)})
    return totais(tudo)


def casar(base, texto):
    """Nome da base mais parecido com um texto livre ("arroz branco cozido"), ou None."""
    q = palavras(texto)
    if not q:
        return None
    melhor, nota_melhor = None, 0
    for nome in base:
        w = palavras(nome)
        if not w:
            continue
        ws = set(w)
        acertos = sum(1 for p in q if p in ws or any(x.startswith(p) or p.startswith(x) for x in ws if len(p) > 3 and len(x) > 3))
        nota = acertos / len(q) - 0.02 * max(0, len(w) - len(q)) + (0.3 if w[0] == q[0] else 0) + (0.05 if base[nome]['medidas'] else 0)
        if acertos and nota > nota_melhor:
            melhor, nota_melhor = nome, nota
    return melhor if nota_melhor >= 0.8 else None


def substitutos(base, nome, qtd, medida='', limite=5):
    """Trocas com perfil de macros parecido e mesma caloria (ou mesma proteína, se o alimento é proteico)."""
    a = base.get(nome)
    if not a or a['kcal'] <= 0:
        return []
    orig = item(base, nome, qtd, medida)
    if orig['kcal'] <= 0:
        return []
    perfil = lambda x: (x['p'] * 4 / x['kcal'], x['c'] * 4 / x['kcal'], x['g'] * 9 / x['kcal'])
    po = perfil(a)
    por_proteina = eh_proteico(a)
    candidatos = []
    for b in base.values():
        if b['nome'] == nome or b['kcal'] <= 0 or b['unidade'] not in ('g', 'ml'):
            continue
        pb = perfil(b)
        dist = sum((x - y) ** 2 for x, y in zip(po, pb)) ** .5
        if a['grupo'] and b['grupo'] != a['grupo']:
            dist += 0.12
        if not b['medidas']:
            dist += 0.08  # prefere alimentos comuns (que têm medida caseira)
        # alimento pronto não vira ingrediente cru, farinha ou pó (e vice-versa)
        crus = r'\b(cru|crua|po|farinha|seco|seca|desidratad[oa])\b'
        if bool(re.search(crus, sem_acento(b['nome']))) != bool(re.search(crus, sem_acento(nome))):
            dist += 0.35
        candidatos.append((dist, b))
    candidatos.sort(key=lambda x: x[0])
    saida = []
    for dist, b in candidatos[:limite * 3]:
        gramas = (orig['p'] / b['p'] * 100) if por_proteina and b['p'] > 0 else (orig['kcal'] / b['kcal'] * 100)
        if gramas <= 0 or gramas > 1500:
            continue
        m = b['medidas'][0] if b['medidas'] else None
        if m and gramas / m['g'] >= 0.5:
            q = arredondar(gramas / m['g'], m['nome'], 'g')
            i = item(base, b['nome'], q, m['nome'])
        else:
            i = item(base, b['nome'], arredondar(gramas, '', 'g'), '')
        saida.append({'nome': b['nome'], 'quantidade': i['qtd'], 'unidade': i['rotulo'], 'gramas': round(i['gramas'] or 0),
                      'kcal': round(i['kcal']), 'p': round(i['p'], 1), 'c': round(i['c'], 1), 'g': round(i['g'], 1)})
        if len(saida) == limite:
            break
    return saida


@nutri_bp.route('/api/dieta/ajustar', methods=['POST'])
def rota_ajustar():
    conn = get_db()
    base = base_do_profissional(conn)
    conn.close()
    if base is None:
        return jsonify({'erro': 'Acesso negado.'}), 403
    d = request.get_json(silent=True) or {}
    try:
        kcal = float(d.get('kcal') or 0) or None
        prot = float(d.get('proteina') or 0) or None
    except ValueError:
        return jsonify({'erro': 'Meta inválida.'}), 400
    if not kcal and not prot:
        return jsonify({'erro': 'Informe a meta de calorias e/ou de proteína.'}), 400
    refeicoes = d.get('refeicoes') if isinstance(d.get('refeicoes'), list) else []
    refeicoes = [{**r, 'alimentos': (r.get('alimentos') or [])[:40]} for r in refeicoes[:12] if isinstance(r, dict)]
    if not any((r.get('alimentos') or []) for r in refeicoes):
        return jsonify({'erro': 'A dieta ainda não tem alimentos.'}), 400
    refeicoes = ajustar(base, refeicoes, kcal, prot)
    return jsonify({'refeicoes': refeicoes, 'totais': completar(base, refeicoes)})


@nutri_bp.route('/api/public/substitutos', methods=['POST'])
def rota_substitutos():
    d = request.get_json(silent=True) or {}
    conn = get_db()
    aluno = conn.execute("SELECT org_id FROM alunos WHERE token_compartilhamento = ?", (d.get('token') or '',)).fetchone()
    if not aluno:
        conn.close()
        return jsonify({'erro': 'Link do aluno inválido.'}), 401
    base = base_alimentos(conn, [aluno['org_id']])
    conn.close()
    nome = d.get('nome') or ''
    if nome not in base:
        nome = casar(base, nome) or ''
    if not nome:
        return jsonify({'erro': 'Não encontrei esse alimento na base.'}), 404
    return jsonify({'alimento': nome, 'opcoes': substitutos(base, nome, d.get('quantidade') or 100, d.get('medida') or '')})
