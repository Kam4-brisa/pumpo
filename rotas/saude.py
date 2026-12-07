"""Dados do relógio lidos do Health Connect pelo app Android do aluno.

- saude_dias: resumo de cada dia (passos, calorias ativas, minutos de exercício e batimentos médios nos exercícios).
  Sincronizar de novo o mesmo dia só atualiza os números, não duplica.
- saude_exercicios: cada exercício do relógio (tipo, duração, calorias, batimentos). Corridas vão para a tabela
  de corridas (rotas/corrida.py), para não contar duas vezes.
- O aluno vê só os dele (pelo token do link); o profissional vê os dos alunos que ele pode ver.

Uso dos dados: carga e condicionamento (rotas/analise.py), "Precisa de atenção" e atividade dos alunos,
gasto calórico medido na sugestão de dieta (rotas/anamnese.py) e contexto dos rascunhos com IA.
"""
import json
import re
from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request

from db import get_db
from rotas.acesso import pode_aluno

saude_bp = Blueprint('saude', __name__)

DIAS_GUARDADOS = 30

TIPOS = {
    'BIKING': 'Bike', 'BIKING_STATIONARY': 'Bike ergométrica', 'WALKING': 'Caminhada', 'HIKING': 'Trilha',
    'SWIMMING_POOL': 'Natação', 'SWIMMING_OPEN_WATER': 'Natação (águas abertas)', 'STRENGTH_TRAINING': 'Musculação',
    'WEIGHTLIFTING': 'Musculação', 'CALISTHENICS': 'Calistenia', 'HIGH_INTENSITY_INTERVAL_TRAINING': 'HIIT',
    'BOOT_CAMP': 'Funcional', 'EXERCISE_CLASS': 'Aula coletiva', 'ELLIPTICAL': 'Elíptico', 'ROWING': 'Remo',
    'ROWING_MACHINE': 'Remo ergômetro', 'STAIR_CLIMBING': 'Escada', 'STAIR_CLIMBING_MACHINE': 'Simulador de escada',
    'YOGA': 'Yoga', 'PILATES': 'Pilates', 'STRETCHING': 'Alongamento', 'DANCING': 'Dança', 'SOCCER': 'Futebol',
    'BASKETBALL': 'Basquete', 'VOLLEYBALL': 'Vôlei', 'TENNIS': 'Tênis', 'TABLE_TENNIS': 'Tênis de mesa',
    'BADMINTON': 'Badminton', 'SQUASH': 'Squash', 'BOXING': 'Boxe', 'MARTIAL_ARTS': 'Artes marciais',
    'HANDBALL': 'Handebol', 'SURFING': 'Surfe', 'SKATING': 'Patinação', 'ROCK_CLIMBING': 'Escalada',
    'PADDLING': 'Canoagem', 'GYMNASTICS': 'Ginástica', 'OTHER': 'Exercício',
}
CORRIDA = {'RUNNING', 'RUNNING_TREADMILL'}
MUSCULACAO = {'STRENGTH_TRAINING', 'WEIGHTLIFTING', 'CALISTHENICS'}
# esforço (0-10) quando o exercício não tem batimentos
ESFORCO_TIPO = {'WALKING': 3, 'YOGA': 2, 'STRETCHING': 2, 'GUIDED_BREATHING': 1, 'PILATES': 4, 'HIKING': 4,
                'HIGH_INTENSITY_INTERVAL_TRAINING': 8, 'BOOT_CAMP': 7, 'BOXING': 7, 'MARTIAL_ARTS': 7}


def init_tabelas(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS saude_dias (
        aluno_id INTEGER NOT NULL, dia TEXT NOT NULL, passos INTEGER, calorias INTEGER,
        exercicio_min INTEGER, fc_media INTEGER, atualizado_em TEXT, PRIMARY KEY (aluno_id, dia))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS saude_exercicios (
        aluno_id INTEGER NOT NULL, externo_id TEXT NOT NULL, inicio TEXT NOT NULL, tipo TEXT, duracao_min REAL,
        calorias INTEGER, distancia_km REAL, fc_media INTEGER, fc_max INTEGER, origem TEXT, atualizado_em TEXT,
        PRIMARY KEY (aluno_id, externo_id))""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_saude_ex_aluno ON saude_exercicios(aluno_id, inicio)")


def _int(v, maximo):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return int(round(v)) if 0 <= v <= maximo else None


def _real(v, maximo):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return round(v, 2) if 0 <= v <= maximo else None


# ---------------------------------------------------------------- números usados pelo resto do sistema
def fc_maxima(conn, aluno_id):
    """FC máxima estimada (Tanaka: 208 - 0,7 x idade) pela data de nascimento da anamnese; None se não houver."""
    from rotas.anamnese import idade
    row = conn.execute("SELECT anamnese FROM alunos WHERE id = ?", (aluno_id,)).fetchone()
    try: ana = json.loads(row['anamnese']) if row and row['anamnese'] else {}
    except (TypeError, ValueError): ana = {}
    anos = idade(ana.get('nascimento')) if isinstance(ana, dict) else None
    return round(208 - 0.7 * anos) if anos and 10 <= anos <= 100 else None


def esforco(tipo, fc_media, fc_max):
    """Esforço 0-10 do exercício: pela % da FC máxima quando tem batimentos, senão pelo tipo."""
    if fc_media:
        pct = fc_media / (fc_max or 185)
        return 2 if pct < .5 else 3 if pct < .6 else 4 if pct < .7 else 6 if pct < .8 else 8 if pct < .9 else 9
    return ESFORCO_TIPO.get(tipo, 5)


def exercicios(conn, aluno_id, desde):
    return [dict(r) for r in conn.execute(
        """SELECT externo_id, inicio, tipo, duracao_min, calorias, distancia_km, fc_media, fc_max FROM saude_exercicios
           WHERE aluno_id = ? AND inicio >= ? ORDER BY inicio DESC""", (aluno_id, desde))]


def cargas_relogio(conn, aluno_id, desde):
    """Carga dos exercícios do relógio no critério da musculação (minutos x esforço).
    Musculação do relógio num dia em que o aluno registrou treino no Pumpo não conta de novo."""
    dias_treino = {r[0] for r in conn.execute("""SELECT substr(data, 1, 10) FROM treinos_concluidos
                                                 WHERE aluno_id = ? AND data >= ? AND COALESCE(status, '') != 'Descansou'""", (aluno_id, desde))}
    fc_max = fc_maxima(conn, aluno_id)
    cargas = []
    for e in exercicios(conn, aluno_id, desde):
        dia = e['inicio'][:10]
        if e['tipo'] in MUSCULACAO and dia in dias_treino:
            continue
        cargas.append({'dia': dia, 'carga': (e['duracao_min'] or 0) * esforco(e['tipo'], e['fc_media'], fc_max), 'relogio': True})
    return cargas


def medias(conn, aluno_id, dias=14):
    """Médias diárias do relógio nos últimos `dias` (só dias com dado). None se houver menos de 5 dias."""
    corte = (date.today() - timedelta(days=dias)).isoformat()
    hoje = date.today().isoformat()
    linhas = conn.execute("""SELECT passos, calorias FROM saude_dias WHERE aluno_id = ? AND dia >= ? AND dia < ?""",
                          (aluno_id, corte, hoje)).fetchall()  # hoje fica de fora: o dia ainda não acabou
    if len(linhas) < 5:
        return None
    def media(campo):
        v = [r[campo] for r in linhas if r[campo]]
        return round(sum(v) / len(v)) if len(v) >= 5 else None
    return {'dias': len(linhas), 'passos': media('passos'), 'calorias_ativas': media('calorias')}


def queda_passos(conn, aluno_id):
    """Passos dos últimos 7 dias muito abaixo dos 21 dias anteriores (aluno parou de se mexer). Devolve o aviso ou None."""
    hoje = date.today()
    linhas = {r['dia']: r['passos'] for r in conn.execute(
        "SELECT dia, passos FROM saude_dias WHERE aluno_id = ? AND dia >= ? AND dia < ? AND passos > 0",
        (aluno_id, (hoje - timedelta(days=28)).isoformat(), hoje.isoformat()))}
    c7 = (hoje - timedelta(days=7)).isoformat()
    recentes = [v for d, v in linhas.items() if d >= c7]
    antes = [v for d, v in linhas.items() if d < c7]
    if len(recentes) < 4 or len(antes) < 10:
        return None
    m7, m21 = sum(recentes) / len(recentes), sum(antes) / len(antes)
    if m21 < 3000 or m7 >= m21 * 0.6:
        return None
    return {'media_7d': round(m7), 'media_antes': round(m21), 'queda_pct': round((1 - m7 / m21) * 100)}


def contexto_ia(conn, aluno_id):
    """Resumo do relógio para os rascunhos e o resumo com IA. None se o aluno não sincroniza."""
    m = medias(conn, aluno_id)
    ex = exercicios(conn, aluno_id, (date.today() - timedelta(days=28)).isoformat())
    if not m and not ex:
        return None
    por_tipo = {}
    for e in ex:
        t = por_tipo.setdefault(TIPOS.get(e['tipo'], 'Exercício'), {'vezes': 0, 'minutos': 0})
        t['vezes'] += 1
        t['minutos'] += round(e['duracao_min'] or 0)
    return {'passos_por_dia_14d': (m or {}).get('passos'), 'calorias_ativas_por_dia_14d': (m or {}).get('calorias_ativas'),
            'exercicios_do_relogio_28d': por_tipo or None, 'queda_de_passos': queda_passos(conn, aluno_id)}


def texto_ia(conn, aluno_id):
    """Uma linha com os dados do relógio para o pedido dos rascunhos com IA ('' se o aluno não sincroniza)."""
    c = contexto_ia(conn, aluno_id)
    if not c:
        return ''
    partes = []
    if c['passos_por_dia_14d']:
        partes.append(f"{c['passos_por_dia_14d']} passos/dia")
    if c['calorias_ativas_por_dia_14d']:
        partes.append(f"{c['calorias_ativas_por_dia_14d']} kcal ativas/dia")
    if c['exercicios_do_relogio_28d']:
        partes.append('exercícios em 4 semanas: ' + ', '.join(f"{n} {v['vezes']}x ({v['minutos']} min)" for n, v in c['exercicios_do_relogio_28d'].items()))
    if c['queda_de_passos']:
        partes.append(f"passos caíram {c['queda_de_passos']['queda_pct']}% na última semana")
    return f"Dados do relógio do aluno (médias de 14 dias): {'; '.join(partes)}.\n" if partes else ''


# ---------------------------------------------------------------- telas
def resumo(conn, aluno_id):
    corte = (date.today() - timedelta(days=DIAS_GUARDADOS - 1)).isoformat()
    dias = [dict(r) for r in conn.execute(
        """SELECT dia, passos, calorias, exercicio_min, fc_media FROM saude_dias
           WHERE aluno_id = ? AND dia >= ? ORDER BY dia""", (aluno_id, corte))]
    ult = conn.execute("SELECT MAX(atualizado_em) FROM saude_dias WHERE aluno_id = ?", (aluno_id,)).fetchone()[0]
    ex = [{**{k: e[k] for k in ('inicio', 'duracao_min', 'calorias', 'distancia_km', 'fc_media')}, 'tipo': TIPOS.get(e['tipo'], 'Exercício')}
          for e in exercicios(conn, aluno_id, corte)[:20]]
    return {"dias": dias, "exercicios": ex, "sincronizado_em": ult}


def _aluno_token(conn, token):
    if not isinstance(token, str) or not token: return None
    return conn.execute("SELECT id FROM alunos WHERE token_compartilhamento = ?", (token,)).fetchone()


@saude_bp.route('/api/saude/<int:aluno_id>')
def do_aluno(aluno_id):
    conn = get_db()
    try:
        if not pode_aluno(conn, aluno_id, 'clinico'):
            return jsonify({"erro": "Aluno não encontrado."}), 404
        return jsonify(resumo(conn, aluno_id))
    finally:
        conn.close()


@saude_bp.route('/api/public/saude/<token>')
def meus_dados(token):
    conn = get_db()
    try:
        a = _aluno_token(conn, token)
        if not a:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        return jsonify(resumo(conn, a['id']))
    finally:
        conn.close()


def _gravar_exercicios(conn, aluno_id, lista, corte, agora):
    """Exercícios do relógio: corridas vão para a tabela de corridas, o resto para saude_exercicios. Devolve quantos gravou."""
    from rotas.corrida import gravar_corridas
    corridas, n = [], 0
    for e in (lista or [])[:300]:
        e = e or {}
        ext = str(e.get('id') or '').strip()[:120]
        tipo = str(e.get('tipo') or 'OTHER').strip().upper()[:40]
        try: inicio = datetime.fromisoformat(str(e.get('inicio') or ''))
        except ValueError: continue
        dur = _real(e.get('duracao_min'), 1440)
        if not ext or not dur or inicio.date().isoformat() < corte:
            continue
        if tipo in CORRIDA:
            corridas.append({'id': ext, 'inicio': inicio.isoformat(timespec='minutes'), 'duracao_min': dur,
                             'distancia_km': e.get('distancia_km'), 'fc_media': e.get('fc_media'), 'origem': e.get('origem')})
            continue
        conn.execute("""INSERT INTO saude_exercicios (aluno_id, externo_id, inicio, tipo, duracao_min, calorias, distancia_km, fc_media, fc_max, origem, atualizado_em)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(aluno_id, externo_id) DO UPDATE SET inicio = excluded.inicio, tipo = excluded.tipo, duracao_min = excluded.duracao_min,
                          calorias = excluded.calorias, distancia_km = excluded.distancia_km, fc_media = excluded.fc_media, fc_max = excluded.fc_max,
                          origem = excluded.origem, atualizado_em = excluded.atualizado_em""",
                     (aluno_id, ext, inicio.strftime('%Y-%m-%d %H:%M'), tipo if tipo in TIPOS or tipo == 'GUIDED_BREATHING' else 'OTHER', dur,
                      _int(e.get('calorias'), 10000), _real(e.get('distancia_km'), 500), _int(e.get('fc_media'), 240), _int(e.get('fc_max'), 250),
                      str(e.get('origem') or '').strip()[:80] or None, agora))
        n += 1
    return n + gravar_corridas(conn, aluno_id, corridas)


@saude_bp.route('/api/public/saude/importar', methods=['POST'])
def importar():
    """Resumo diário e exercícios lidos do Health Connect. Aceita só os últimos 30 dias e números dentro do possível."""
    data = request.get_json(silent=True) or {}
    conn = get_db()
    try:
        a = _aluno_token(conn, data.get('token'))
        if not a:
            return jsonify({"erro": "Aluno não encontrado."}), 404
        hoje = date.today()
        corte = (hoje - timedelta(days=DIAS_GUARDADOS + 1)).isoformat()
        amanha = (hoje + timedelta(days=1)).isoformat()  # fuso do celular pode estar um dia à frente
        agora = datetime.now().isoformat(timespec='seconds')
        salvos = 0
        for d in (data.get('dias') or [])[:DIAS_GUARDADOS + 2]:
            d = d or {}
            dia = str(d.get('dia') or '')
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', dia) or not corte <= dia <= amanha:
                continue
            valores = (_int(d.get('passos'), 150000), _int(d.get('calorias'), 15000),
                       _int(d.get('exercicio_min'), 1440), _int(d.get('fc_media'), 240))
            if not any(valores):
                continue
            conn.execute("""INSERT INTO saude_dias (aluno_id, dia, passos, calorias, exercicio_min, fc_media, atualizado_em)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(aluno_id, dia) DO UPDATE SET passos = excluded.passos, calorias = excluded.calorias,
                              exercicio_min = excluded.exercicio_min, fc_media = excluded.fc_media, atualizado_em = excluded.atualizado_em""",
                         (a['id'], dia, *valores, agora))
            salvos += 1
        exercicios_n = _gravar_exercicios(conn, a['id'], data.get('exercicios'), corte, agora)
        conn.commit()
        return jsonify({"status": "sucesso", "dias": salvos, "exercicios": exercicios_n})
    finally:
        conn.close()
