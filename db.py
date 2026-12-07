import json
import sqlite3
import os
import secrets
import uuid
from datetime import datetime
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.environ.get('DB_PATH', os.path.join(BASE_DIR, 'sistema_v4.db'))

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def plano_efetivo(plano, vencimento):
    """Plano que vale hoje. Um plano pago com vencimento no passado volta a funcionar
    como grátis (limites do grátis), sem bloquear a conta nem apagar dados."""
    if (plano or 'free') != 'pago':
        return 'free'
    if vencimento and str(vencimento)[:10] < datetime.now().strftime('%Y-%m-%d'):
        return 'free'
    return 'pago'

NOME_ALUNO_DEMO = "Aluno Exemplo (Demo)"


def criar_aluno_demo(conn, org_id):
    """Aluno de exemplo que toda conta nova recebe para testar o app."""
    conn.execute("INSERT INTO alunos (nome, objetivo, peso_inicial, created_by, org_id, token_compartilhamento) VALUES (?, ?, ?, ?, ?, ?)",
                 (NOME_ALUNO_DEMO, "Emagrecimento", 82.5, org_id, org_id, str(uuid.uuid4())))

def init_db():
    with get_db() as conn:
        # TABELA: USUÁRIOS E ORGANIZAÇÕES
        conn.execute('''CREATE TABLE IF NOT EXISTS usuarios (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, senha TEXT NOT NULL, role TEXT NOT NULL, owner_id INTEGER, status INTEGER DEFAULT 1, limite_licencas INTEGER DEFAULT 5, nome_completo TEXT, documento TEXT)''')
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN logo TEXT")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN registro_profissional TEXT")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN vencimento TEXT")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN limite_conexoes INTEGER DEFAULT 1")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN sessoes_ativas TEXT DEFAULT '[]'")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN ultimo_login TEXT")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN cor_primaria TEXT DEFAULT '#4d7c0f'")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN limite_alunos INTEGER DEFAULT 5")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN instagram TEXT")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN observacao TEXT")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN email TEXT")
        except: pass
        try: conn.execute("ALTER TABLE usuarios ADD COLUMN google_id TEXT")
        except: pass
        # Migrações que rodam uma vez só
        conn.execute("CREATE TABLE IF NOT EXISTS migracoes (nome TEXT PRIMARY KEY, aplicada_em TEXT)")
        if not conn.execute("SELECT 1 FROM migracoes WHERE nome = 'cor_volt'").fetchone():
            # Quem nunca mudou a cor do app do aluno sai do azul antigo para a cor nova da marca
            conn.execute("UPDATE usuarios SET cor_primaria = '#4d7c0f' WHERE cor_primaria IS NULL OR lower(cor_primaria) = '#0ea5e9'")
            conn.execute("INSERT INTO migracoes (nome, aplicada_em) VALUES ('cor_volt', ?)", (datetime.now().isoformat(timespec='seconds'),))
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_email ON usuarios(email) WHERE email IS NOT NULL")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_google ON usuarios(google_id) WHERE google_id IS NOT NULL")
        try:
            conn.execute("ALTER TABLE usuarios ADD COLUMN plano TEXT DEFAULT 'free'")
            # Contas que já existiam antes do plano grátis continuam como pagas
            conn.execute("UPDATE usuarios SET plano = 'pago'")
        except: pass

        # TABELA: USO DIÁRIO DA IA (limite do plano grátis)
        conn.execute('''CREATE TABLE IF NOT EXISTS ia_contador (aluno_id INTEGER NOT NULL, data TEXT NOT NULL, tipo TEXT NOT NULL, qtd INTEGER DEFAULT 0, PRIMARY KEY (aluno_id, data, tipo))''')

        # TABELA: ALIMENTOS
        conn.execute('''CREATE TABLE IF NOT EXISTS alimentos (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, p REAL, c REAL, g REAL, owner_id INTEGER)''')
        try: conn.execute("ALTER TABLE alimentos ADD COLUMN kcal REAL DEFAULT 0")
        except: pass
        try: conn.execute("ALTER TABLE alimentos ADD COLUMN fibras REAL DEFAULT 0")
        except: pass
        try: conn.execute("ALTER TABLE alimentos ADD COLUMN sodio REAL DEFAULT 0")
        except: pass
        try: conn.execute("ALTER TABLE alimentos ADD COLUMN unidade TEXT DEFAULT 'g'")
        except: pass
        try: conn.execute("ALTER TABLE alimentos ADD COLUMN porcao REAL DEFAULT 100")
        except: pass

        # TABELAS: ALUNOS, DIETAS E TREINOS
        conn.execute('''CREATE TABLE IF NOT EXISTS dietas (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER UNIQUE NOT NULL, conteudo_json TEXT NOT NULL, data_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS treinos (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER UNIQUE NOT NULL, conteudo_json TEXT NOT NULL, data_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS alunos (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, objetivo TEXT, peso_inicial REAL, created_by INTEGER, org_id INTEGER)''')
        try: conn.execute("ALTER TABLE alunos ADD COLUMN anamnese TEXT")
        except: pass
        try: conn.execute("ALTER TABLE alunos ADD COLUMN token_compartilhamento TEXT")
        except: pass

        # TABELA: EVOLUÇÃO
        conn.execute('''CREATE TABLE IF NOT EXISTS evolucao (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER, data TEXT, peso REAL, bf REAL, cintura REAL, braco REAL, coxa REAL)''')
        try: conn.execute("ALTER TABLE evolucao ADD COLUMN foto_frente TEXT")
        except: pass
        try: conn.execute("ALTER TABLE evolucao ADD COLUMN foto_perfil TEXT")
        except: pass
        try: conn.execute("ALTER TABLE evolucao ADD COLUMN foto_costas TEXT")
        except: pass

        # TABELAS: FINANÇAS E SAAS MASTER
        conn.execute('''CREATE TABLE IF NOT EXISTS financas (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT, tipo TEXT, descricao TEXT, valor REAL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS metas_financeiras (id INTEGER PRIMARY KEY, mrr REAL, ads REAL)''')
        
        # TABELAS: ACOMPANHAMENTO DO ALUNO
        conn.execute('''CREATE TABLE IF NOT EXISTS checkins (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER, data TEXT, peso REAL, feedback TEXT, status_leitura INTEGER DEFAULT 0)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS diario_alimentar (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER, data TEXT, descricao TEXT, analise_ia TEXT)''')
        try: conn.execute("ALTER TABLE diario_alimentar ADD COLUMN foto TEXT")
        except: pass

        # TABELAS: UTILITÁRIOS
        conn.execute('''CREATE TABLE IF NOT EXISTS modelos (id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL, tipo TEXT NOT NULL, nome TEXT NOT NULL, conteudo_json TEXT NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS parceiros_produtos (id INTEGER PRIMARY KEY AUTOINCREMENT, loja TEXT NOT NULL, categoria TEXT NOT NULL, titulo TEXT NOT NULL, preco TEXT, imagem TEXT, link TEXT NOT NULL)''')

        # TABELA: LOGS DE TREINO
        conn.execute('''CREATE TABLE IF NOT EXISTS treinos_concluidos (id INTEGER PRIMARY KEY AUTOINCREMENT, aluno_id INTEGER, data TEXT, treino_nome TEXT, status TEXT)''')
        try: conn.execute("ALTER TABLE treinos_concluidos ADD COLUMN duracao INTEGER DEFAULT 0")
        except: pass
        try: conn.execute("ALTER TABLE treinos_concluidos ADD COLUMN volume_total REAL DEFAULT 0")
        except: pass
        try: conn.execute("ALTER TABLE treinos_concluidos ADD COLUMN kcal_gastas REAL DEFAULT 0")
        except: pass

        # TABELA: FINANÇAS DO PERSONAL
        conn.execute('''CREATE TABLE IF NOT EXISTS org_financas (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            owner_id INTEGER NOT NULL, 
            data TEXT, 
            tipo TEXT, 
            descricao TEXT, 
            valor REAL
        )''')

        try: conn.execute("ALTER TABLE alimentos ADD COLUMN grupo TEXT")
        except: pass
        importar_taco(conn)

        # Alimentos cadastrados sem calorias: calcula pelos macros (4 kcal/g proteína e carbo, 9 kcal/g gordura)
        conn.execute("""UPDATE alimentos SET kcal = ROUND(COALESCE(p,0)*4 + COALESCE(c,0)*4 + COALESCE(g,0)*9, 1)
                        WHERE (kcal IS NULL OR kcal = 0) AND (COALESCE(p,0) + COALESCE(c,0) + COALESCE(g,0)) > 0""")

        conn.execute("INSERT OR IGNORE INTO metas_financeiras (id, mrr, ads) VALUES (1, 5000, 500)")
        conn.commit()

    criar_admin_inicial()
    garantir_admins_por_email()

def garantir_admins_por_email():
    """ADMIN_EMAILS (separados por vírgula): essas contas viram admin ao subir o servidor.
    - Não existe conta com o e-mail: cria uma admin sem senha (entra com o Google ou define a senha pelo "esqueci minha senha").
    - Existe e é profissional sem alunos: vira admin (as sessões abertas são encerradas).
    - Existe e já tem alunos ou é da equipe de alguém: não mexe, para não tirar os alunos do profissional. Fica no log."""
    emails = [e.strip().lower() for e in os.environ.get('ADMIN_EMAILS', '').split(',') if '@' in e]
    if not emails:
        return
    conn = get_db()
    try:
        for email in emails:
            u = conn.execute("SELECT id, role, owner_id FROM usuarios WHERE lower(email) = ?", (email,)).fetchone()
            if not u:
                base = ''.join(ch for ch in email.split('@')[0] if ch.isalnum() or ch in '._')[:25] or 'admin'
                nome, n = base, 1
                while conn.execute("SELECT 1 FROM usuarios WHERE username = ?", (nome,)).fetchone():
                    n += 1
                    nome = f"{base}{n}"
                # senha aleatória que ninguém conhece: entra pelo Google ou redefine pelo e-mail
                conn.execute("""INSERT INTO usuarios (username, email, senha, role, nome_completo, status, plano)
                                VALUES (?, ?, ?, 'admin', 'Admin', 1, 'pago')""",
                             (nome, email, generate_password_hash(secrets.token_urlsafe(32))))
                print(f"[pumpo] Conta admin criada para {email}.", flush=True)
            elif u['role'] != 'admin':
                tem_alunos = conn.execute("SELECT 1 FROM alunos WHERE org_id = ? LIMIT 1", (u['id'],)).fetchone()
                if tem_alunos or u['role'] == 'funcionario':
                    print(f"[pumpo] ADMIN_EMAILS: {email} é uma conta de profissional em uso; não virou admin.", flush=True)
                    continue
                conn.execute("UPDATE usuarios SET role = 'admin', sessoes_ativas = '[]' WHERE id = ?", (u['id'],))
                print(f"[pumpo] {email} agora é admin.", flush=True)
        conn.commit()
    finally:
        conn.close()

def importar_taco(conn):
    """Base pública de alimentos: Tabela Brasileira de Composição de Alimentos (TACO, 4ª ed., NEPA/UNICAMP).
    Valores por 100 g. Só insere o que ainda não existe, então rodar de novo não duplica nada."""
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dados', 'taco.json')
    if not os.path.exists(caminho):
        return
    existentes = {r[0] for r in conn.execute("SELECT nome FROM alimentos WHERE owner_id IS NULL")}
    with open(caminho, encoding='utf-8') as f:
        novos = [a for a in json.load(f) if a['nome'] not in existentes]
    conn.executemany("""INSERT INTO alimentos (nome, p, c, g, kcal, fibras, sodio, unidade, porcao, grupo, owner_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 'g', 100, ?, NULL)""",
                     [(a['nome'], a['p'], a['c'], a['g'], a['kcal'], a['fibras'], a['sodio'], a['grupo']) for a in novos])

def criar_admin_inicial():
    """Cria o primeiro admin num banco vazio. A senha vem de ADMIN_PASSWORD;
    sem ela, é gerada uma senha aleatória e mostrada uma única vez no log."""
    conn = get_db()
    existe = conn.execute("SELECT 1 FROM usuarios WHERE role = 'admin'").fetchone()
    if not existe:
        senha_txt = os.environ.get('ADMIN_PASSWORD') or secrets.token_urlsafe(12)
        conn.execute("INSERT INTO usuarios (username, senha, role, nome_completo, status, plano) VALUES (?, ?, ?, ?, ?, 'pago')",
                     ('admin', generate_password_hash(senha_txt), 'admin', 'Master Admin', 1))
        conn.commit()
        if not os.environ.get('ADMIN_PASSWORD'):
            print(f"[pumpo] Admin inicial criado. Usuário: admin | Senha: {senha_txt} (troque depois de entrar)", flush=True)
    conn.close()