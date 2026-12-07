# Pumpo

**Dieta e treino no celular do seu aluno.**

Painel web para personal trainers e nutricionistas prescreverem dieta e treino, acompanharem a evolução de cada aluno e entregarem tudo num app no celular do aluno, com IA que lê o prato e responde dúvidas. SaaS B2B2C: o profissional paga, o aluno usa de graça. Site e app em 12 idiomas.

---

## Sumário

- [Funcionalidades](#funcionalidades)
- [Stack](#stack)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Rodando localmente](#rodando-localmente)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Deploy](#deploy)
- [Idiomas (i18n)](#idiomas-i18n)
- [App do aluno (Android)](#app-do-aluno-android)
- [Documentação interna](#documentação-interna)

---

## Funcionalidades

**Profissional (painel)**
- Prescrição de dieta (base TACO) e de treino (fichas, vídeos, registro de carga).
- Acompanhamento: alerta de quem parou, dor relatada, curva de peso, evolução e fotos de antes/depois.
- Avaliação física com calculadoras (TMB, % de gordura, IMC, 1RM, zonas de FC, VO₂...) salvando no histórico.
- Anamnese, agenda de aulas, mensalidades dos alunos, importação de dados.
- Organizações: nutri e personal na mesma conta, com responsáveis por aluno e financeiro.

**Aluno (app)**
- Entra com um código, vê dieta, treino e lista de compras.
- IA que calcula macros pela foto do prato e assistente para dúvidas.
- Corrida, dados de saúde do celular e notificações.

**Negócio**
- Planos por número de alunos (grátis até 5), pagamento via Asaas (Pix, boleto, cartão).
- Cupons de parceiro (`/c/CODIGO`) com comissão recorrente.
- E-mails automáticos, métricas e painel de admin.

**Site público / SEO**
- Landing, tour, cadastro, comparações ("alternativa a…"), guias e calculadoras públicas.
- Páginas traduzidas no servidor em `/<idioma>/...`, sitemap, `llms-full.txt` e IndexNow.

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.12, Flask 3, Gunicorn |
| Banco | SQLite (`DB_PATH`) |
| Frontend | Templates Jinja + JS e CSS puros (`static/`) |
| IA | Gemini ou API compatível com OpenAI (`IA_PROVEDOR`) |
| Pagamentos | Asaas |
| App do aluno | Capacitor 8 (Android) |
| Deploy | Docker no Coolify |

## Estrutura do projeto

```
app.py              Aplicação Flask: registra blueprints e rotas principais
db.py               Conexão e criação das tabelas SQLite
conta.py            Contas e planos
seguranca.py        Chave secreta e cabeçalhos de segurança
limite.py           Limite de requisições por IP e bloqueio temporário
traducao.py         Prefixo de idioma (/en/, /es/...) e páginas traduzidas no servidor
uploads.py          Upload e validação de imagens

rotas/              Blueprints por área
  personal.py, nutri.py, avaliacao.py, anamnese.py, corrida.py, saude.py
  ia.py, ia_pro.py              IA do aluno e do profissional
  org.py, acesso.py             Organizações e permissões
  pagamento.py, cupons.py, mensalidades.py
  emails.py, emails_idiomas.py, metricas.py, admin.py
  conteudo.py, comparar.py, seo.py    Páginas públicas e SEO
  entrada_aluno.py, primeiros_passos.py, importar.py, analise.py, conta_seguranca.py

templates/          Páginas Jinja (pg_* = páginas públicas de conteúdo; _* = parciais)
static/             CSS, JS, ícones, imagens e i18n/*.json (traduções)
dados/              taco.json (alimentos), medidas.json, dados de SEO
app_aluno/          App Android do aluno (Capacitor)
ferramentas/        extrair_textos.py (i18n) e midia/ (prints e vídeos de demonstração)
_legado/            Código antigo, fora de uso
```

## Rodando localmente

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:COOKIE_SECURE = "0"
python app.py
```

Abre em `http://localhost:5055` (porta via `PORTA`). Sem `IA_API_KEY` as funções de IA ficam indisponíveis; sem `ASAAS_API_KEY` o pagamento não funciona.

## Variáveis de ambiente

| Grupo | Variáveis |
|---|---|
| Geral | `SECRET_KEY`, `PUBLIC_URL`, `DOMINIO_PRINCIPAL`, `PORTA`, `COOKIE_SECURE`, `CONTATO_EMAIL`, `EMPRESA_NOME`, `EMPRESA_DOCUMENTO` |
| Banco e arquivos | `DB_PATH`, `UPLOAD_DIR`, `UPLOAD_MAX_MB` |
| Backup | `BACKUP_DIR`, `BACKUP_DIAS`, `BACKUP_S3_PASTA`, `BACKUP_S3_REGIAO` |
| Admin | `ADMIN_EMAILS`, `ADMIN_PASSWORD` |
| Login Google | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` |
| E-mail | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `EMAIL_REMETENTE` |
| IA | `IA_PROVEDOR`, `IA_API_KEY`, `IA_BASE_URL`, `IA_MODELO`, `IA_TEMPERATURA`, `IA_TIMEOUT` |
| Pagamento | `ASAAS_API_KEY`, `ASAAS_AMBIENTE` (`sandbox`/`producao`), `ASAAS_WEBHOOK_TOKEN` |
| Limites | `FREE_LIMITE_ALUNOS`, `FREE_LIMITE_CHAT_DIA`, `FREE_LIMITE_IA_PRO_DIA`, `FREE_LIMITE_REFEICOES_DIA`, `PAGO_LIMITE_CHAT_DIA`, `PAGO_LIMITE_IA_PRO_DIA` |

Sem `SECRET_KEY`, uma chave aleatória é gerada e guardada ao lado do banco.

## Deploy

A branch `main` faz **deploy automático** no Coolify usando o `Dockerfile`:

- Gunicorn com 2 workers × 8 threads na porta 8000.
- Banco e uploads no volume `/data` (`DB_PATH=/data/sistema_v4.db`). Na primeira subida, o banco do repositório é copiado para o volume se ainda não existir.

## Idiomas (i18n)

12 idiomas: pt, en, es, zh, hi, ar, fr, bn, ru, id, de, ja (lista oficial em `traducao.py`).

1. Texto de tela novo: rodar `python ferramentas/extrair_textos.py`.
2. Traduzir as chaves vazias em `static/i18n/{en,es,zh,hi,ar,fr,bn,ru,id,de,ja}.json`.
3. Página pública nova: incluir em `PAGINAS` do `traducao.py` **e** do `static/js/i18n.js`.

## App do aluno (Android)

```powershell
cd app_aluno
npm install
npm run preparar   # só na primeira vez
npm run apk
```

## Licença

Todos os direitos reservados. O código está aberto só para consulta e avaliação do TCC; veja [`LICENSE`](LICENSE).
