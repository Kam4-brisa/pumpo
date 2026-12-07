"""Cria o admin master ou redefine a senha dele (e desliga o 2FA, se ele perdeu o celular). Uso: python conta.py <usuario>
A senha é digitada na hora (não fica no código nem aparece na tela)."""
import getpass
import os
import sqlite3
import sys

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NOME_BANCO = os.environ.get('DB_PATH', os.path.join(BASE_DIR, 'sistema_v4.db'))


def configurar_admin_master(login_admin):
    senha = getpass.getpass('Nova senha do admin (mínimo 12 caracteres): ')
    if len(senha) < 12:
        sys.exit('Senha curta demais.')
    if senha != getpass.getpass('Repita a senha: '):
        sys.exit('As senhas não conferem.')
    senha_segura = generate_password_hash(senha)

    conn = sqlite3.connect(NOME_BANCO)
    try:
        conn.execute("INSERT INTO usuarios (username, senha, role, nome_completo, status) VALUES (?, ?, 'admin', 'Master Admin', 1)",
                     (login_admin, senha_segura))
        print(f"Admin '{login_admin}' criado.")
    except sqlite3.IntegrityError:
        # já existe: só troca a senha, e só se for mesmo admin
        # é o caminho de recuperação de quem tem acesso ao servidor: também desliga a verificação em duas etapas
        cur = conn.execute("""UPDATE usuarios SET senha = ?, sessoes_ativas = '[]', totp_segredo = NULL, totp_pendente = NULL,
                              totp_recuperacao = NULL WHERE username = ? AND role = 'admin'""", (senha_segura, login_admin))
        if not cur.rowcount:
            sys.exit(f"'{login_admin}' existe mas não é admin. Nada foi alterado.")
        print(f"Senha do admin '{login_admin}' redefinida; sessões encerradas e verificação em duas etapas desligada.")
    conn.commit()
    conn.close()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Uso: python conta.py <usuario>')
    configurar_admin_master(sys.argv[1])
