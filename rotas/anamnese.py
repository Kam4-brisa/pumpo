"""Anamnese aplicada na prescrição: avisos para o editor de dieta e de treino, alimentos e exercícios que
conflitam com alergias, restrições e lesões, e sugestões para preencher o "Gerar com IA".
São regras fixas, sem IA: dado de saúde não sai do servidor por aqui."""
import json
import re
from datetime import date

from flask import Blueprint, jsonify, request

from db import get_db
from rotas.acesso import contexto, pode_aluno, pode_area
from rotas.nutri import sem_acento

anamnese_bp = Blueprint('anamnese', __name__)

# ---------------------------------------------------------------- dieta
# termos procurados no nome do alimento (sem acento, minúsculo); nivel: alto = não usar, medio = conferir
INTOLERANCIAS = {
    'Lactose': ('alto', ['leite', 'queijo', 'iogurte', 'requeijao', 'creme de leite', 'manteiga', 'doce de leite', 'leite condensado',
                         'coalhada', 'bebida lactea', 'chantilly', 'sorvete', 'pudim', 'nata', 'ricota', 'mussarela', 'catupiry']),
    'Glúten': ('alto', ['pao', 'trigo', 'macarrao', 'biscoito', 'bolacha', 'bolo', 'torrada', 'cevada', 'centeio', 'pizza', 'massa',
                        'lasanha', 'esfiha', 'croissant', 'empada', 'pastel', 'coxinha', 'nhoque', 'panqueca', 'cerveja', 'malte']),
    'Amendoim': ('alto', ['amendoim', 'pacoca', 'pe-de-moleque', 'pe de moleque']),
    'Frutos do Mar': ('alto', ['camarao', 'lagosta', 'caranguejo', 'siri', 'mexilhao', 'ostra', 'lula', 'polvo', 'marisco', 'sururu', 'vieira']),
    'Ovo': ('alto', ['ovo', 'omelete', 'maionese', 'gemada', 'quindim', 'suspiro', 'fios de ovos']),
    'Soja': ('alto', ['soja', 'tofu', 'shoyu', 'misso', 'edamame', 'proteina texturizada']),
}
# termos que parecem conflito mas não são ("leite de coco" não tem lactose, "pão de queijo" não tem glúten)
EXCECOES = {
    'Lactose': ['leite de coco', 'leite de soja', 'leite de amendoa', 'leite de aveia', 'leite de castanha', 'sem lactose', 'zero lactose', 'manteiga de amendoim', 'manteiga de cacau'],
    'Glúten': ['pao de queijo', 'sem gluten', 'massa de tapioca', 'biscoito de polvilho', 'bolo de mandioca', 'bolo de milho', 'macarrao de arroz'],
    'Soja': ['molho ingles'],
    'Ovo': ['ovo de pascoa'],
}
CARNES = ['carne', 'frango', 'peixe', 'bacon', 'presunto', 'salsicha', 'linguica', 'peru', 'atum', 'sardinha', 'salmao', 'tilapia',
          'porco', 'suino', 'bovina', 'mortadela', 'salame', 'hamburguer', 'file', 'pernil', 'costela', 'figado', 'bife', 'charque',
          'camarao', 'pescada', 'bacalhau', 'merluza', 'corvina', 'pintado', 'coracao', 'moela', 'almondega', 'kibe', 'quibe']
EMBUTIDOS = ['presunto', 'salsicha', 'linguica', 'bacon', 'mortadela', 'salame', 'peito de peru', 'blanquet', 'charque', 'carne seca',
             'caldo', 'tempero pronto', 'salgadinho', 'azeitona', 'shoyu', 'miojo', 'macarrao instantaneo']
ACUCARES = ['acucar', 'doce', 'refrigerante', 'mel', 'rapadura', 'geleia', 'bala', 'chocolate', 'sorvete', 'pudim', 'brigadeiro',
            'leite condensado', 'suco industrializado', 'melado', 'goiabada', 'marmelada', 'bolo']

# ---------------------------------------------------------------- treino
# região da lesão -> termos no texto da anamnese e exercícios que carregam a região
REGIOES = {
    'joelho': (['joelho', 'menisco', 'lca', 'ligamento cruzado', 'patela', 'condromalacia', 'rotula'],
               ['agachamento', 'leg press', 'extensora', 'afundo', 'passada', 'bulgaro', 'salto', 'step up', 'subida no banco', 'sissy',
                'hack', 'burpee', 'box jump', 'pular corda', 'corrida', 'polichinelo', 'thruster', 'avanco']),
    'lombar': (['lombar', 'coluna', 'hernia', 'ciatico', 'lombalgia', 'protrusao', 'escoliose', 'disco'],
               ['levantamento terra', 'terra', 'stiff', 'good morning', 'remada curvada', 'agachamento livre', 'agachamento frontal',
                'hiperextensao', 'cavalinho', 'kettlebell swing', 'clean', 'thruster', 'desenvolvimento com barra', 'abdominal remador']),
    'ombro': (['ombro', 'manguito', 'bursite', 'luxacao', 'supraespinhal', 'tendinite no ombro'],
              ['desenvolvimento', 'elevacao lateral', 'elevacao frontal', 'supino', 'paralelas', 'atras da nuca', 'crucifixo', 'pullover',
               'barra fixa', 'arnold', 'remada alta', 'mergulho', 'flexao de braco', 'corda naval', 'arremesso']),
    'cervical': (['cervical', 'pescoco'], ['encolhimento', 'atras da nuca', 'desenvolvimento', 'remada alta']),
    'punho': (['punho', 'pulso', 'tunel do carpo', 'carpo'], ['rosca de punho', 'flexao de braco', 'supino', 'rosca direta', 'prancha', 'burpee']),
    'cotovelo': (['cotovelo', 'epicondilite'], ['triceps testa', 'triceps frances', 'rosca', 'supino fechado', 'paralelas', 'triceps banco']),
    'tornozelo': (['tornozelo', 'entorse', 'tendao de aquiles', 'aquiles', 'fascite'], ['salto', 'corrida', 'pular corda', 'panturrilha', 'box jump', 'burpee', 'polichinelo']),
    'quadril': (['quadril', 'artrose de quadril', 'bursite trocanterica'], ['agachamento', 'afundo', 'passada', 'bulgaro', 'abducao', 'abdutora', 'adutora', 'sumo']),
}


def carregar(conn, aluno_id):
    r = conn.execute("SELECT anamnese, nome, objetivo, peso_inicial FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    try:
        ana = json.loads(r['anamnese']) if r and r['anamnese'] else {}
    except (ValueError, TypeError):
        ana = {}
    return (ana if isinstance(ana, dict) else {}), r


def _lista(v):
    return [x for x in (v if isinstance(v, list) else []) if isinstance(x, str) and x and x != 'Nenhuma']


def _txt(v):
    return str(v or '').strip()


def _termos_livres(texto):
    """"brócolis, fígado e jiló" -> ['brocolis', 'figado', 'jilo']"""
    return [t for t in (sem_acento(x).strip() for x in re.split(r'[,;/\n]| e ', _txt(texto))) if len(t) >= 3 and t not in ('nada', 'nenhum', 'nenhuma')]


def idade(nascimento):
    try:
        n = date.fromisoformat(str(nascimento)[:10])
    except ValueError:
        return None
    hoje = date.today()
    return hoje.year - n.year - ((hoje.month, hoje.day) < (n.month, n.day))


def alertas_dieta(ana):
    avisos, regras = [], []
    intol = _lista(ana.get('intol'))
    for i in intol:
        nivel, termos = INTOLERANCIAS.get(i, ('alto', [sem_acento(i)]))
        regras.append({'motivo': f'Intolerância/alergia: {i}', 'nivel': nivel, 'termos': termos, 'excecoes': EXCECOES.get(i, [])})
    if intol:
        avisos.append({'nivel': 'alto', 'titulo': 'Intolerâncias e alergias', 'texto': ', '.join(intol)})
    restr = _txt(ana.get('restricoes'))
    if restr:
        avisos.append({'nivel': 'alto', 'titulo': 'Restrições alimentares', 'texto': restr})
        r = sem_acento(restr)
        if 'vegan' in r:
            regras.append({'motivo': 'Aluno vegano', 'nivel': 'alto', 'termos': CARNES + ['ovo', 'leite', 'queijo', 'iogurte', 'mel', 'manteiga', 'requeijao']})
        elif 'vegetarian' in r:
            regras.append({'motivo': 'Aluno vegetariano', 'nivel': 'alto', 'termos': CARNES, 'excecoes': ['soja', 'proteina texturizada']})
        if 'gluten' in r and 'Glúten' not in intol:
            regras.append({'motivo': 'Restrição: glúten', 'nivel': 'alto', 'termos': INTOLERANCIAS['Glúten'][1], 'excecoes': EXCECOES['Glúten']})
        if 'lactose' in r and 'Lactose' not in intol:
            regras.append({'motivo': 'Restrição: lactose', 'nivel': 'alto', 'termos': INTOLERANCIAS['Lactose'][1], 'excecoes': EXCECOES['Lactose']})
    nao = _termos_livres(ana.get('nao-gosta'))
    if nao:
        regras.append({'motivo': 'Aluno não gosta', 'nivel': 'info', 'termos': nao})
        avisos.append({'nivel': 'info', 'titulo': 'Não gosta de', 'texto': _txt(ana.get('nao-gosta'))})
    doencas = _lista(ana.get('doencas'))
    if 'Diabetes' in doencas:
        avisos.append({'nivel': 'alto', 'titulo': 'Diabetes', 'texto': 'Controle de carboidratos e distribuição ao longo do dia; atenção a açúcares e doces.'})
        regras.append({'motivo': 'Diabetes: açúcar simples', 'nivel': 'medio', 'termos': ACUCARES})
    if 'Hipertensão' in doencas:
        avisos.append({'nivel': 'alto', 'titulo': 'Hipertensão', 'texto': 'Atenção ao sódio: embutidos, temperos prontos e ultraprocessados.'})
        regras.append({'motivo': 'Hipertensão: sódio alto', 'nivel': 'medio', 'termos': EMBUTIDOS})
    outras = [d for d in doencas if d not in ('Diabetes', 'Hipertensão')]
    if outras:
        avisos.append({'nivel': 'medio', 'titulo': 'Outras condições', 'texto': ', '.join(outras)})
    if _txt(ana.get('medicamentos')):
        avisos.append({'nivel': 'medio', 'titulo': 'Medicamentos em uso', 'texto': _txt(ana.get('medicamentos'))})
    if _txt(ana.get('lista-suplementos')):
        avisos.append({'nivel': 'info', 'titulo': 'Suplementos que já usa', 'texto': _txt(ana.get('lista-suplementos'))})
    if _txt(ana.get('favoritos')):
        avisos.append({'nivel': 'info', 'titulo': 'Gosta de', 'texto': _txt(ana.get('favoritos'))})
    return avisos, regras


def alertas_treino(ana):
    avisos, regras = [], []
    texto = sem_acento(' '.join([_txt(ana.get('lesoes')), _txt(ana.get('cirurgias'))]))
    for regiao, (sinais, exercicios) in REGIOES.items():
        if any(re.search(r'\b' + re.escape(s), texto) for s in sinais):
            regras.append({'motivo': f'Lesão/limitação: {regiao}', 'nivel': 'alto', 'termos': exercicios})
    if _txt(ana.get('lesoes')):
        avisos.append({'nivel': 'alto', 'titulo': 'Lesões e limitações', 'texto': _txt(ana.get('lesoes'))})
    cir = _txt(ana.get('cirurgias'))
    if cir and sem_acento(cir) not in ('nenhuma', 'nao', 'nada'):
        avisos.append({'nivel': 'medio', 'titulo': 'Cirurgias anteriores', 'texto': cir})
    doencas = _lista(ana.get('doencas'))
    textos = {
        'Cardiopatia': ('alto', 'Exige liberação médica. Evite esforço máximo e monitore a frequência cardíaca.'),
        'Hipertensão': ('alto', 'Evite prender a respiração (Valsalva), cargas máximas e isometria longa.'),
        'Osteoporose': ('alto', 'Cuidado com impacto e flexão da coluna com carga; priorize exercícios guiados.'),
        'Diabetes': ('medio', 'Risco de hipoglicemia: oriente comer antes e ter carboidrato por perto.'),
    }
    for d in doencas:
        if d in textos:
            avisos.append({'nivel': textos[d][0], 'titulo': d, 'texto': textos[d][1]})
    if 'Cardiopatia' in doencas:
        regras.append({'motivo': 'Cardiopatia: esforço máximo', 'nivel': 'medio', 'termos': ['hiit', 'burpee', 'box jump', 'thruster', 'corda naval', 'sprint']})
    if 'Osteoporose' in doencas:
        regras.append({'motivo': 'Osteoporose: impacto/flexão com carga', 'nivel': 'medio', 'termos': ['salto', 'box jump', 'burpee', 'pular corda', 'good morning', 'abdominal supra']})
    if _txt(ana.get('medicamentos')):
        avisos.append({'nivel': 'medio', 'titulo': 'Medicamentos em uso', 'texto': _txt(ana.get('medicamentos'))})
    cond = _txt(ana.get('cond'))
    info = [x for x in [
        f"condicionamento {cond}/5" if cond else '',
        f"treina {ana.get('freq')}" if ana.get('freq') else '',
        f"{ana.get('tempo-treino')} por sessão" if ana.get('tempo-treino') else '',
        f"local: {ana.get('local')}" if ana.get('local') else '',
        f"pratica há {ana.get('tempo-pratica')}" if ana.get('tempo-pratica') else '',
    ] if x]
    if info:
        avisos.append({'nivel': 'info', 'titulo': 'Rotina de treino', 'texto': ', '.join(info)})
    sono = _txt(ana.get('sono'))
    if sono in ('Regular', 'Ruim', 'Péssimo') or _txt(ana.get('stress')) in ('4', '5'):
        avisos.append({'nivel': 'info', 'titulo': 'Recuperação', 'texto': f"Sono {sono.lower() or 'não informado'}, estresse {ana.get('stress') or '?'}/5: considere volume menor e mais descanso."})
    return avisos, regras


def sugestoes(ana, aluno, area, relogio=None):
    """Valores para preencher o modal "Gerar com IA" (o profissional vê e pode mudar tudo).
    relogio: médias do relógio (rotas/saude.py → medias); quando existem, o gasto vem medido em vez do fator de atividade."""
    s = {}
    if area == 'dieta':
        restr = [*_lista(ana.get('intol')), _txt(ana.get('restricoes'))]
        s['restricoes'] = ', '.join(x for x in restr if x)
        pref = [f"gosta de: {_txt(ana.get('favoritos'))}" if _txt(ana.get('favoritos')) else '',
                f"não gosta de: {_txt(ana.get('nao-gosta'))}" if _txt(ana.get('nao-gosta')) else '',
                f"objetivo: {_txt(ana.get('objetivo-principal'))}" if _txt(ana.get('objetivo-principal')) else '',
                'diabetes: controlar carboidratos' if 'Diabetes' in _lista(ana.get('doencas')) else '',
                'hipertensão: pouco sódio' if 'Hipertensão' in _lista(ana.get('doencas')) else '']
        s['preferencias'] = '; '.join(x for x in pref if x)
        m = re.match(r'(\d+)', _txt(ana.get('refeicoes')))
        if m:
            s['refeicoes'] = min(max(int(m.group(1)), 3), 6)
        # gasto estimado (Mifflin-St Jeor) com o objetivo, quando a anamnese tem os dados
        try:
            peso = float(ana.get('peso') or (aluno['peso_inicial'] if aluno else 0) or 0)
            alt = float(ana.get('altura') or 0)
        except (TypeError, ValueError):
            peso = alt = 0
        anos = idade(ana.get('nascimento'))
        if peso and alt and anos and ana.get('sexo') in ('Masculino', 'Feminino'):
            tmb = 10 * peso + 6.25 * alt - 5 * anos + (5 if ana['sexo'] == 'Masculino' else -161)
            m = re.match(r'(\d)', _txt(ana.get('freq')))
            dias = int(m.group(1)) if m and ana.get('ativo') != 'Não' else 0
            fator = 1.2 if dias == 0 else 1.375 if dias <= 2 else 1.55 if dias <= 4 else 1.725
            gasto, origem = tmb * fator, 'anamnese'
            # relógio: metabolismo basal + digestão (~10%) + calorias ativas medidas; sem calorias, pelos passos
            if relogio and relogio.get('calorias_ativas'):
                gasto = tmb * 1.1 + relogio['calorias_ativas']
                origem = 'relogio'
            elif relogio and relogio.get('passos'):
                gasto = tmb * 1.2 + relogio['passos'] * peso * 0.0005
                origem = 'passos'
            gasto = min(max(gasto, tmb * 1.1), tmb * 2.4)  # protege de leitura absurda do relógio
            obj = sem_acento(ana.get('objetivo-principal') or (aluno['objetivo'] if aluno else '') or '')
            ajuste = 0.8 if 'emagrec' in obj or 'defini' in obj else 1.1 if 'hipertrof' in obj or 'massa' in obj else 1.0
            s['kcal'] = int(round(gasto * ajuste / 50) * 50)
            s['proteina'] = int(round(peso * (2.0 if ajuste != 1.0 else 1.6)))
            # a tela monta a frase (para traduzir): de onde veio o gasto, quanto e o ajuste pelo objetivo
            s['gasto'] = {'kcal': round(gasto), 'origem': origem, 'ajuste': 'deficit' if ajuste < 1 else 'superavit' if ajuste > 1 else None}
    else:
        restr = [_txt(ana.get('lesoes')), _txt(ana.get('cirurgias')) if sem_acento(ana.get('cirurgias') or '') not in ('', 'nenhuma') else '',
                 ', '.join(d for d in _lista(ana.get('doencas')) if d in ('Cardiopatia', 'Hipertensão', 'Osteoporose', 'Diabetes'))]
        s['restricoes'] = '; '.join(x for x in restr if x)
        m = re.match(r'(\d)', _txt(ana.get('freq')))
        if m:
            s['dias'] = min(max(int(m.group(1)), 2), 6)
        m = re.match(r'(\d+)', _txt(ana.get('tempo-treino')))
        if m:
            s['duracao'] = min([40, 60, 75, 90], key=lambda x: abs(x - int(m.group(1))))
        s['nivel'] = {'1': 'Iniciante', '2': 'Iniciante', '3': 'Intermediário', '4': 'Avançado', '5': 'Avançado'}.get(_txt(ana.get('cond')))
        s['local'] = {'Em casa': 'Em casa com halteres e elásticos', 'Ao ar livre': 'Só peso corporal', 'Academia': 'Academia completa'}.get(_txt(ana.get('local')))
        obj = sem_acento(ana.get('objetivo-principal') or '')
        s['objetivo'] = ('Emagrecimento' if 'emagrec' in obj else 'Hipertrofia' if 'hipertrof' in obj or 'defini' in obj else
                         'Condicionamento' if 'perform' in obj else 'Saúde e iniciante' if 'saude' in obj or 'reabilit' in obj else None)
        s['preferencias'] = '; '.join(x for x in [f"modalidades: {_txt(ana.get('modalidades'))}" if _txt(ana.get('modalidades')) else ''] if x)
    return {k: v for k, v in s.items() if v not in (None, '')}


@anamnese_bp.route('/api/org/anamnese_alertas/<int:aluno_id>')
def rota_alertas(aluno_id):
    area = request.args.get('area')
    if area not in ('dieta', 'treino'):
        return jsonify({'erro': 'Área inválida.'}), 400
    conn = get_db()
    ctx = contexto(conn)
    # anamnese é dado clínico: precisa da área (dieta/treino) e da área clínica
    if not ctx or not pode_area(ctx, 'clinico') or not pode_aluno(conn, aluno_id, area, ctx):
        conn.close()
        return jsonify({'tem_anamnese': False, 'sem_permissao': True, 'avisos': [], 'regras': [], 'sugestoes': {}})
    ana, aluno = carregar(conn, aluno_id)
    from rotas.saude import medias
    relogio = medias(conn, aluno_id) if area == 'dieta' else None
    conn.close()
    if not ana:
        return jsonify({'tem_anamnese': False, 'avisos': [], 'regras': [], 'sugestoes': {}})
    avisos, regras = alertas_dieta(ana) if area == 'dieta' else alertas_treino(ana)
    ordem = {'alto': 0, 'medio': 1, 'info': 2}
    avisos.sort(key=lambda a: ordem[a['nivel']])
    return jsonify({'tem_anamnese': True, 'avisos': avisos, 'regras': regras, 'sugestoes': sugestoes(ana, aluno, area, relogio)})


# ---------------------------------------------------------------- preenchida pelo aluno (app do aluno)
# Os mesmos campos (e valores) da anamnese do painel, para o que o aluno preencher aparecer lá.
PARQ = [
    'Algum médico já disse que você tem problema no coração e que só deve fazer atividade física recomendada por um médico?',
    'Você sente dor no peito quando faz atividade física?',
    'No último mês, você sentiu dor no peito sem estar fazendo atividade física?',
    'Você perde o equilíbrio por tontura ou já desmaiou alguma vez?',
    'Você tem algum problema nos ossos ou nas articulações que pode piorar com atividade física?',
    'Algum médico receita remédio para sua pressão ou para o coração?',
    'Você sabe de algum outro motivo pelo qual não deveria fazer atividade física?',
]
CAMPOS_TEXTO = ('nascimento', 'sexo', 'telefone', 'profissao', 'peso', 'altura', 'meta-peso', 'medicamentos', 'cirurgias', 'lesoes',
                'tabagismo', 'alcool', 'sono', 'horas-sono', 'stress', 'ativo', 'freq', 'tempo-treino', 'local', 'modalidades',
                'tempo-pratica', 'cond', 'refeicoes', 'restricoes', 'nao-gosta', 'favoritos', 'suplementos', 'lista-suplementos',
                'objetivo-principal', 'prazo', 'motivacao', 'comp')
CAMPOS_LISTA = {
    'doencas': ('Diabetes', 'Hipertensão', 'Cardiopatia', 'Hipotireoidismo', 'Hipertireoidismo', 'Osteoporose', 'Ansiedade/Depressão', 'Nenhuma'),
    'intol': ('Lactose', 'Glúten', 'Amendoim', 'Frutos do Mar', 'Ovo', 'Soja', 'Nenhuma'),
}


def _aluno_por_token(conn, token):
    if not isinstance(token, str) or not token:
        return None
    return conn.execute("SELECT id, nome, objetivo, peso_inicial, anamnese FROM alunos WHERE token_compartilhamento = ?", (token,)).fetchone()


def _ler(r):
    try:
        return json.loads(r['anamnese']) if r and r['anamnese'] else {}
    except (TypeError, ValueError):
        return {}


@anamnese_bp.route('/api/public/anamnese/<token>')
def anamnese_do_aluno(token):
    conn = get_db()
    a = _aluno_por_token(conn, token)
    conn.close()
    if not a:
        return jsonify({'erro': 'Aluno não encontrado.'}), 404
    ana = _ler(a)
    # só o que o próprio aluno preenche (as anotações do profissional ficam de fora)
    campos = {k: ana.get(k) for k in (*CAMPOS_TEXTO, *CAMPOS_LISTA, 'parq') if ana.get(k) not in (None, '', [])}
    if not campos.get('peso') and a['peso_inicial']:
        campos['peso'] = a['peso_inicial']
    return jsonify({'campos': campos, 'pendente': not ana.get('parq'), 'preenchida_em': ana.get('preenchida_pelo_aluno'),
                    'parq_perguntas': PARQ})


@anamnese_bp.route('/api/public/anamnese', methods=['POST'])
def salvar_anamnese_do_aluno():
    from datetime import datetime
    d = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        a = _aluno_por_token(conn, d.get('token'))
        if not a:
            return jsonify({'erro': 'Aluno não encontrado.'}), 404
        campos = d.get('campos') or {}
        parq = campos.get('parq') or {}
        respostas = {f'q{i + 1}': parq.get(f'q{i + 1}') for i in range(len(PARQ))}
        if any(v not in ('Sim', 'Não') for v in respostas.values()):
            return jsonify({'erro': 'Responda todas as perguntas de saúde (PAR-Q).'}), 400
        if d.get('declaracao') is not True:
            return jsonify({'erro': 'Confirme que as informações são verdadeiras.'}), 400
        ana = _ler(a)
        for k in CAMPOS_TEXTO:
            v = str(campos.get(k) or '').strip()[:600]
            if v:
                ana[k] = v
        for k, validos in CAMPOS_LISTA.items():
            if isinstance(campos.get(k), list):
                ana[k] = [v for v in campos[k] if v in validos]
        agora = datetime.now().isoformat(timespec='seconds')
        ana.update({'parq': respostas, 'parq_positivo': 'Sim' in respostas.values(), 'preenchida_pelo_aluno': agora, 'declaracao_em': agora})
        extra, params = '', []
        try:
            peso = float(str(ana.get('peso')).replace(',', '.'))
            if not a['peso_inicial'] and 20 <= peso <= 400:
                extra, params = ', peso_inicial = ?', [peso]
        except (TypeError, ValueError):
            pass
        if not a['objetivo'] and ana.get('objetivo-principal'):
            extra += ', objetivo = ?'
            params.append(ana['objetivo-principal'][:120])
        conn.execute(f"UPDATE alunos SET anamnese = ?{extra} WHERE id = ?", [json.dumps(ana, ensure_ascii=False), *params, a['id']])
        conn.commit()
        return jsonify({'status': 'sucesso', 'parq_positivo': ana['parq_positivo']})
    finally:
        conn.close()
