"""Imagens enviadas pelo app (fotos do diário, fotos de avaliação e logo do profissional).

Antes as imagens iam em base64 direto para o SQLite, o que faz o banco crescer rápido.
Agora viram arquivos em UPLOAD_DIR (por padrão, a pasta "uploads" ao lado do banco,
ou seja, /data/uploads no servidor) e o banco guarda só o caminho /uploads/<pasta>/<arquivo>.
"""
import base64
import os
import re
import uuid

from db import DB_NAME

UPLOAD_DIR = os.environ.get('UPLOAD_DIR', os.path.join(os.path.dirname(os.path.abspath(DB_NAME)), 'uploads'))
TAMANHO_MAXIMO = int(os.environ.get('UPLOAD_MAX_MB', '6')) * 1024 * 1024
PASTAS = {'diario', 'evolucao', 'logos'}

# Tipo declarado -> (extensão, assinatura dos primeiros bytes do arquivo)
TIPOS = {
    'image/jpeg': ('jpg', (b'\xff\xd8\xff',)),
    'image/jpg': ('jpg', (b'\xff\xd8\xff',)),
    'image/png': ('png', (b'\x89PNG\r\n\x1a\n',)),
    'image/webp': ('webp', (b'RIFF',)),
    'image/gif': ('gif', (b'GIF87a', b'GIF89a')),
}
NOME_VALIDO = re.compile(r'^[0-9a-f]{32}\.(jpg|png|webp|gif)$')


class ImagemInvalida(ValueError):
    pass


def salvar_imagem(valor, pasta):
    """Recebe o valor que veio do navegador e devolve o que deve ir para o banco.

    - vazio: continua vazio
    - caminho /uploads/... já salvo antes: mantém
    - data URL (data:image/...;base64,...): grava o arquivo e devolve o caminho
    - qualquer outra coisa: recusa (ImagemInvalida)
    """
    if not valor:
        return ''
    valor = str(valor)
    if valor.startswith('/uploads/'):
        partes = valor.split('/')
        if len(partes) == 4 and partes[2] in PASTAS and NOME_VALIDO.match(partes[3]):
            return valor
        raise ImagemInvalida('Caminho de imagem inválido.')
    m = re.match(r'^data:(image/[a-z+]+);base64,(.+)$', valor, re.S | re.I)
    if not m:
        raise ImagemInvalida('Formato de imagem não suportado.')
    tipo = m.group(1).lower()
    if tipo not in TIPOS:
        raise ImagemInvalida('Use uma imagem JPG, PNG, WEBP ou GIF.')
    if len(m.group(2)) * 3 // 4 > TAMANHO_MAXIMO:
        raise ImagemInvalida(f'Imagem muito grande (máximo {TAMANHO_MAXIMO // (1024 * 1024)} MB).')
    try:
        dados = base64.b64decode(m.group(2), validate=False)
    except Exception:
        raise ImagemInvalida('Imagem corrompida.')
    ext, assinaturas = TIPOS[tipo]
    if not any(dados.startswith(a) for a in assinaturas):
        raise ImagemInvalida('O arquivo não é uma imagem válida.')

    destino = os.path.join(UPLOAD_DIR, pasta)
    os.makedirs(destino, exist_ok=True)
    nome = f'{uuid.uuid4().hex}.{ext}'
    with open(os.path.join(destino, nome), 'wb') as f:
        f.write(dados)
    return f'/uploads/{pasta}/{nome}'


def caminho_arquivo(pasta, nome):
    """Caminho no disco de um arquivo servido em /uploads, ou None se o nome não for válido."""
    if pasta not in PASTAS or not NOME_VALIDO.match(nome):
        return None
    return os.path.join(UPLOAD_DIR, pasta)


def migrar_imagens_do_banco(conn):
    """Move para arquivos as imagens que ainda estão em base64 dentro do banco. Roda no início do app."""
    colunas = [('diario_alimentar', 'foto', 'diario'), ('evolucao', 'foto_frente', 'evolucao'),
               ('evolucao', 'foto_perfil', 'evolucao'), ('evolucao', 'foto_costas', 'evolucao'), ('usuarios', 'logo', 'logos')]
    movidas = 0
    for tabela, coluna, pasta in colunas:
        linhas = conn.execute(f"SELECT id, {coluna} FROM {tabela} WHERE {coluna} LIKE 'data:%'").fetchall()
        for linha in linhas:
            try:
                novo = salvar_imagem(linha[1], pasta)
            except ImagemInvalida:
                novo = ''
            conn.execute(f"UPDATE {tabela} SET {coluna} = ? WHERE id = ?", (novo, linha[0]))
            movidas += 1
    if movidas:
        conn.commit()
        conn.execute("VACUUM")
        print(f"[pumpo] {movidas} imagem(ns) movida(s) do banco para {UPLOAD_DIR}", flush=True)
