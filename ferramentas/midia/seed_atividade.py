"""Parte do seed que escreve direto no banco de .work/ (chamado pelo seed.js).

    seed_atividade.py conta <email> <lang>             -> ajusta a conta (plano pago, sessões) e imprime o id
    seed_atividade.py atividade <org_id> <lang> <ids> <textos> <papeis> <exercicios> <pesos>
"""
import json
import os
import random
import sqlite3
import sys
from datetime import date, datetime, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get('DB_PATH', os.path.join(AQUI, '.work', 'midia.db'))
conn = sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
HOJE = date.today()


def conta(email, lang, nome):
    u = conn.execute("SELECT id FROM usuarios WHERE email = ?", (email,)).fetchone()
    venc = (HOJE + timedelta(days=365)).isoformat()
    conn.execute("""UPDATE usuarios SET plano = 'pago', plano_id = 'consolidado', limite_alunos = 40, vencimento = ?, limite_conexoes = 50,
                    idioma = ?, emails_off = 1, nome_completo = ? WHERE id = ?""", (venc, lang, nome, u['id']))
    # sai o "Aluno Exemplo (Demo)" que toda conta nova ganha
    conn.execute("DELETE FROM alunos WHERE org_id = ? AND nome LIKE 'Aluno Exemplo%'", (u['id'],))
    conn.commit()
    print(u['id'])


def dia(n, hora='18:30'):
    return f"{(HOJE - timedelta(days=n)).isoformat()} {hora}"


def atividade(org_id, lang, ids, textos, papeis, exercicios, pesos):
    rnd = random.Random(42)
    org_id = int(org_id)
    parados = set(papeis['parados'])
    fichas = ['A', 'B', 'C']
    nomes_treino = {'pt': 'Treino {}', 'en': 'Workout {}', 'es': 'Entreno {}', 'zh': '训练 {}', 'ja': 'トレーニング{}', 'hi': 'वर्कआउट {}',
                    'ar': 'التمرين {}', 'fr': 'Séance {}', 'bn': 'ওয়ার্কআউট {}', 'ru': 'Тренировка {}', 'id': 'Latihan {}', 'de': 'Training {}'}[lang]
    # faixa de repetições de cada exercício, tirada da ficha ("8-10" -> (8, 10))
    def faixa(r):
        nums = [int(x) for x in __import__('re').findall(r'\d+', str(r))][:2]
        return (min(nums), max(nums)) if nums else (10, 10)
    faixas = [[faixa(e[2]) for e in bloco] for bloco in exercicios['reps']]
    exercicios = exercicios['nomes']
    carga_ok = set(papeis.get('carga', []))  # quem bateu o topo das reps no agachamento nas 2 últimas sessões
    for idx, aid in enumerate(ids):
        # 5 meses de treino num ritmo estável (3x por semana; a destacada 4x), para a curva de condicionamento
        # ficar equilibrada. Os parados param há 9 a 12 dias.
        ultimo_dia = rnd.randint(9, 12) if idx in parados else (0 if idx == 0 else rnd.randint(0, 2))
        dias_semana = [0, 1, 3, 5] if idx == 0 else sorted({(idx % 2), 2 + (idx % 2), 4 + (idx % 2)})
        n = 150
        seq = 0
        sessoes = []
        while n >= ultimo_dia:
            if (HOJE - timedelta(days=n)).weekday() in dias_semana or n == ultimo_dia:
                sessoes.append(n)
            n -= 1
        cid = None
        for k, n in enumerate(sessoes):
            letra = fichas[seq % 3]
            seq += 1
            cur = conn.execute("""INSERT INTO treinos_concluidos (aluno_id, data, treino_nome, status, duracao, volume_total, pse)
                                  VALUES (?, ?, ?, 'Concluído', ?, 0, ?)""",
                               (aid, dia(n, f"{6 + (idx * 5 + k) % 14:02d}:{['05', '20', '40'][k % 3]}"), nomes_treino.format(letra),
                                rnd.randint(50, 60), rnd.choice([6, 6, 7])))
            cid = cur.lastrowid
            b = fichas.index(letra)
            volume = 0
            semana = (150 - n) // 7
            ultimas_a = [m for m in sessoes if fichas[sessoes.index(m) % 3] == 'A'][-2:]
            for e_i, ex in enumerate(exercicios[b][:4]):
                base = [30, 80, 25, 16][e_i] if letra == 'A' else [12, 30, 30, 6][e_i] if letra == 'B' else [35, 8, 20, 0][e_i]
                if base == 0:
                    continue
                lo, hi = faixas[b][e_i]
                sem = semana
                if letra == 'A' and e_i == 0 and idx in carga_ok and n in ultimas_a:
                    sem = (150 - ultimas_a[0]) // 7  # mesma carga nas duas últimas
                carga = round(base * (1 + 0.012 * sem) / 2.5) * 2.5 if base >= 20 else round(base * (1 + 0.012 * sem))
                nseries = 4 if e_i < 2 else 3
                for s_ in range(1, nseries + 1):
                    if letra == 'A' and e_i == 0 and idx in carga_ok and n in ultimas_a:
                        reps = hi
                    elif s_ == nseries:
                        reps = max(1, lo - 1 if lo == hi else lo)  # última série abaixo do topo: sem sugestão de carga
                    else:
                        reps = rnd.randint(lo, hi)
                    conn.execute("INSERT INTO treino_series (aluno_id, concluido_id, data, exercicio, serie, carga, reps) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                 (aid, cid, dia(n), ex, s_, carga, reps))
                    volume += carga * reps
            conn.execute("UPDATE treinos_concluidos SET volume_total = ? WHERE id = ?", (volume, cid))
        if idx == papeis['dor'] and cid:
            conn.execute("UPDATE treinos_concluidos SET dor = 1, dor_local = ?, obs = ?, pse = 8 WHERE id = ?", (textos['dor_local'], textos['dor_obs'], cid))

        # evolução: 5 avaliações, a cada 3 semanas, com peso caindo (ou subindo para hipertrofia)
        peso0 = float(pesos[idx])
        perda = idx in (0, 2, 7, 10) or pesos[idx] > 85
        bf0 = rnd.uniform(24, 33) if perda else rnd.uniform(14, 22)
        for k in range(5):
            d = (HOJE - timedelta(days=84 - k * 21)).isoformat()
            if idx == 0:
                peso = [72.4, 70.9, 69.6, 68.3, 67.1][k]
                bf = [31.0, 29.6, 28.1, 26.9, 25.5][k]  # a última bate com o Pollock do vídeo da avaliação
                cint = [82, 80, 78.5, 77, 75.5][k]
            else:
                peso = round(peso0 + (-0.9 if perda else 0.5) * k + rnd.uniform(-0.3, 0.3), 1)
                bf = round(bf0 - (1.1 if perda else 0.4) * k, 1)
                cint = round(80 - k * 1.2, 1)
            conn.execute("INSERT INTO evolucao (aluno_id, data, peso, bf, cintura, braco, coxa) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (aid, d, peso, bf, cint, 30 + k * 0.2, 58 - k * 0.4))

    # ficha de saúde (PAR-Q) respondida pelo aluno há 3 semanas: some o convite "Complete sua ficha de saúde" do app
    parq_data = (datetime.now() - timedelta(days=21)).isoformat(timespec='seconds')
    for aid in ids:
        r = conn.execute("SELECT anamnese FROM alunos WHERE id = ?", (aid,)).fetchone()
        ana = json.loads(r['anamnese']) if r['anamnese'] else {}
        ana.update({'parq': {str(i): 'Não' for i in range(1, 8)}, 'parq_positivo': False, 'preenchida_pelo_aluno': parq_data, 'declaracao_em': parq_data})
        conn.execute("UPDATE alunos SET anamnese = ? WHERE id = ?", (json.dumps(ana, ensure_ascii=False), aid))
    for aid in ids:
        conn.execute("INSERT OR IGNORE INTO aluno_sessoes (aluno_id, hash, criado_em, usado_em, aparelho) VALUES (?, ?, ?, ?, 'iPhone')",
                     (aid, f"demo-{aid}", dia(30), dia(0)))

    # check-ins com feedback ainda não lido
    for i, idx in enumerate(papeis['feedback']):
        conn.execute("INSERT INTO checkins (aluno_id, data, peso, feedback, status_leitura) VALUES (?, ?, ?, ?, 0)",
                     (ids[idx], (datetime.now() - timedelta(hours=3 + i * 7)).strftime('%Y-%m-%d %H:%M:%S'), None, textos['feedback'][i]))
    # diário de fotos
    for i, txt in enumerate(textos['diario']):
        conn.execute("INSERT INTO diario_alimentar (aluno_id, data, descricao, analise_ia, foto) VALUES (?, ?, ?, '', NULL)",
                     (ids[i % 3], (datetime.now() - timedelta(hours=2 + i * 5)).strftime('%Y-%m-%d %H:%M'), txt))

    # agenda: aulas fixas na semana
    for i, aid in enumerate(ids[:8]):
        for semana in range(2):
            for dd in ((i % 3), (i % 3) + 2):
                d = HOJE - timedelta(days=HOJE.weekday()) + timedelta(days=dd + semana * 7)
                conn.execute("""INSERT INTO agenda_aulas (org_id, profissional_id, aluno_id, data, hora, duracao, status, criado_em)
                                VALUES (?, ?, ?, ?, ?, 60, 'agendada', ?)""", (org_id, org_id, aid, d.isoformat(), f"{6 + i:02d}:00", datetime.now().isoformat()))

    # mensalidades: todos com plano, a maioria paga
    mes = HOJE.strftime('%Y-%m')
    valores = dict.fromkeys(('pt', 'en', 'es', 'zh', 'ja', 'hi', 'ar', 'fr', 'bn', 'ru', 'id', 'de'), 250)
    for i, aid in enumerate(ids):
        conn.execute("INSERT OR REPLACE INTO mensalidade_planos (aluno_id, org_id, valor, dia_vencimento, ativo, inicio, atualizado_em) VALUES (?, ?, ?, ?, 1, ?, ?)",
                     (aid, org_id, valores[lang] + (i % 3) * 50, [5, 10, 15, 20][i % 4], (HOJE - timedelta(days=120)).strftime('%Y-%m'), datetime.now().isoformat()))
        if i != 5:
            nome = conn.execute("SELECT nome FROM alunos WHERE id = ?", (aid,)).fetchone()['nome']
            cur = conn.execute("INSERT INTO org_financas (owner_id, data, tipo, descricao, valor) VALUES (?, ?, 'receita', ?, ?)",
                               (org_id, HOJE.replace(day=min(5 + i, 28)).isoformat(), f"{MENSALIDADE[lang]} {nome} ({HOJE.strftime('%m/%Y')})", valores[lang] + (i % 3) * 50))
            conn.execute("INSERT OR IGNORE INTO mensalidade_pagamentos (org_id, aluno_id, competencia, valor, pago_em, forma, lancamento_id, criado_em) VALUES (?, ?, ?, ?, ?, 'pix', ?, ?)",
                         (org_id, aid, mes, valores[lang] + (i % 3) * 50, HOJE.replace(day=min(5 + i, 28)).isoformat(), cur.lastrowid, datetime.now().isoformat()))
    financeiro(org_id, lang)
    conn.commit()


MENSALIDADE = {'pt': 'Mensalidade', 'en': 'Monthly fee', 'es': 'Mensualidad', 'zh': '月费', 'ja': '月謝', 'hi': 'मासिक शुल्क', 'ar': 'الاشتراك الشهري',
               'fr': 'Mensualité', 'bn': 'মাসিক ফি', 'ru': 'Абонемент', 'id': 'Iuran bulanan', 'de': 'Monatsbeitrag'}
DESPESAS = {
    'pt': [('Aluguel da sala', 900), ('Anúncios no Instagram', 250), ('Assinatura do Pumpo', 200), ('Elásticos e acessórios', 180)],
    'en': [('Studio rent', 900), ('Instagram ads', 250), ('Pumpo subscription', 200), ('Bands and accessories', 180)],
    'es': [('Alquiler de la sala', 900), ('Anuncios en Instagram', 250), ('Suscripción de Pumpo', 200), ('Bandas y accesorios', 180)],
    'zh': [('工作室租金', 900), ('Instagram 广告', 250), ('Pumpo 订阅', 200), ('弹力带和配件', 180)],
    'ja': [('スタジオ家賃', 900), ('Instagram広告', 250), ('Pumpoの利用料', 200), ('チューブと小物', 180)],
    'hi': [('स्टूडियो का किराया', 900), ('Instagram विज्ञापन', 250), ('Pumpo सब्सक्रिप्शन', 200), ('बैंड और एक्सेसरीज़', 180)],
    'ar': [('إيجار الاستوديو', 900), ('إعلانات Instagram', 250), ('اشتراك Pumpo', 200), ('أشرطة وإكسسوارات', 180)],
    'fr': [('Loyer du studio', 900), ('Publicités Instagram', 250), ('Abonnement Pumpo', 200), ('Élastiques et accessoires', 180)],
    'bn': [('স্টুডিও ভাড়া', 900), ('Instagram বিজ্ঞাপন', 250), ('Pumpo সাবস্ক্রিপশন', 200), ('ব্যান্ড ও আনুষঙ্গিক', 180)],
    'ru': [('Аренда студии', 900), ('Реклама в Instagram', 250), ('Подписка Pumpo', 200), ('Резинки и аксессуары', 180)],
    'id': [('Sewa studio', 900), ('Iklan Instagram', 250), ('Langganan Pumpo', 200), ('Karet dan aksesori', 180)],
    'de': [('Studiomiete', 900), ('Instagram-Werbung', 250), ('Pumpo-Abo', 200), ('Bänder und Zubehör', 180)],
}


def financeiro(org_id, lang):
    """Despesas do mês e os 5 meses anteriores (receitas crescendo), para o gráfico de 6 meses do Financeiro."""
    for n, (desc, v) in enumerate(DESPESAS[lang]):
        conn.execute("INSERT INTO org_financas (owner_id, data, tipo, descricao, valor) VALUES (?, ?, 'despesa', ?, ?)",
                     (org_id, HOJE.replace(day=3 + n * 4).isoformat(), desc, v))
    for m in range(1, 6):
        ano, mes = HOJE.year, HOJE.month - m
        while mes < 1:
            ano, mes = ano - 1, mes + 12
        d = date(ano, mes, 10)
        conn.execute("INSERT INTO org_financas (owner_id, data, tipo, descricao, valor) VALUES (?, ?, 'receita', ?, ?)",
                     (org_id, d.isoformat(), f"{MENSALIDADE[lang]} ({d.strftime('%m/%Y')})", 3600 - m * 260))
        conn.execute("INSERT INTO org_financas (owner_id, data, tipo, descricao, valor) VALUES (?, ?, 'despesa', ?, ?)",
                     (org_id, d.replace(day=5).isoformat(), DESPESAS[lang][0][0], 900 + (m % 2) * 350))


if __name__ == '__main__':
    if sys.argv[1] == 'conta':
        conta(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        a = sys.argv[2:]
        atividade(a[0], a[1], json.loads(a[2]), json.loads(a[3]), json.loads(a[4]), json.loads(a[5]), json.loads(a[6]))
