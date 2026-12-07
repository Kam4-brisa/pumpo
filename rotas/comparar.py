"""Páginas de comparação com concorrentes (Pumpo vs X). Dados num lugar só: revise a cada trimestre.

Regras: só afirmar o que está no site oficial do concorrente ou em fonte pública citada; dizer onde ele é melhor;
e lembrar que prescrever dieta é atribuição do nutricionista (Lei 8.234/91)."""
from flask import Blueprint, abort, render_template

comparar_bp = Blueprint('comparar', __name__)

REVISADO = '2026-09-25'

# linhas da tabela: (rótulo, Pumpo, concorrente). True/False viram ícone; texto aparece como está.
CONCORRENTES = {
    'mfit': {
        'nome': 'MFIT Personal',
        'resumo': 'O MFIT é um app consolidado de treino para personal trainer, com biblioteca grande de vídeos e cobrança de alunos. O Pumpo junta treino e dieta no mesmo app do aluno, para o personal trabalhar junto com o nutricionista, e tem IA que lê o prato e responde dúvidas.',
        'preco': 'R$ 10,90/mês até 3 alunos ou R$ 39,90/mês com alunos ilimitados',
        'tabela': [
            ('Prescrição de treino com vídeos', True, True),
            ('Plano alimentar no app do aluno', True, False),
            ('Nutricionista e personal na mesma conta', True, False),
            ('IA que calcula macros pela foto do prato', True, False),
            ('Assistente de IA para dúvidas do aluno', True, False),
            ('Anamnese e avaliação física', True, True),
            ('Cobrança dos alunos pelo app', False, True),
            ('Plano grátis', 'Até 5 alunos, sem prazo', 'Teste de 10 dias'),
        ],
        'melhor_eles': [
            'Biblioteca com mais de 1.800 vídeos de exercícios.',
            'Preço menor para quem só precisa de treino: R$ 39,90/mês com alunos ilimitados.',
            'Cobrança dos alunos por cartão, boleto e Pix dentro do app.',
            'Base de usuários grande e app nas lojas há anos.',
        ],
        'melhor_nos': [
            'Treino e dieta no mesmo app do aluno, com nutricionista e personal na mesma conta.',
            'IA que analisa a foto do prato e um assistente que responde dúvidas fora do horário.',
            'Alertas de aluno parado, dor relatada e curva de peso direto no card.',
            'Até 5 alunos grátis para sempre, sem teste com prazo.',
        ],
        'para_eles': 'Personal que atende só treino, com muitos alunos, e quer o menor preço por aluno e cobrança integrada.',
        'para_nos': 'Quem atende aluno com treino e dieta juntos (personal + nutri, estúdio ou consultoria) e quer acompanhar de perto quem está seguindo.',
        'fontes': [('Site oficial do MFIT', 'https://www.mfitpersonal.com.br/'),
                   ('Central de ajuda MFIT: quanto custa', 'https://ajuda.mfitpersonal.com.br/ajuda/professor/assinaturas/quanto-custa-para-assinar-o-app-da-mfit/')],
    },
    'tecnofit': {
        'nome': 'Tecnofit Personal',
        'resumo': 'O Tecnofit Personal é o app gratuito da Tecnofit para personal trainer montar treinos com vídeos e controlar mensalidades. O Pumpo é pago a partir de 6 alunos, mas junta treino e dieta no mesmo app do aluno e tem IA para o dia a dia.',
        'preco': 'Gratuito',
        'tabela': [
            ('Prescrição de treino com vídeos', True, True),
            ('Plano alimentar no app do aluno', True, False),
            ('Nutricionista e personal na mesma conta', True, False),
            ('IA que calcula macros pela foto do prato', True, False),
            ('Assistente de IA para dúvidas do aluno', True, False),
            ('Controle de mensalidades', True, True),
            ('Preço', 'Grátis até 5 alunos; pago acima disso', 'Gratuito'),
        ],
        'melhor_eles': [
            'É gratuito.',
            'Biblioteca com mais de 600 exercícios com vídeo.',
            'Faz parte do ecossistema Tecnofit, usado por muitas academias e boxes.',
        ],
        'melhor_nos': [
            'Treino e dieta no mesmo app do aluno, com nutricionista e personal na mesma conta.',
            'IA que analisa a foto do prato e responde dúvidas do aluno.',
            'Avaliação física com 8 calculadoras salvando no histórico, e agenda de aulas presenciais.',
            'App do aluno com a sua marca e em 12 idiomas.',
        ],
        'para_eles': 'Personal que só prescreve treino e não quer pagar nada, ou que já trabalha dentro de uma academia que usa Tecnofit.',
        'para_nos': 'Quem quer treino e dieta juntos, trabalha com nutricionista e quer IA e acompanhamento ativo do aluno.',
        'fontes': [('Tecnofit Personal (site oficial)', 'https://www.tecnofit.com.br/solucoes-tecnofit-personal/')],
    },
    'dietbox': {
        'nome': 'Dietbox',
        'resumo': 'O Dietbox é um software completo para nutricionista, com app do paciente, agenda e antropometria. O Pumpo é mais simples na parte de consultório, mas junta a dieta do nutricionista e o treino do personal no mesmo app do aluno.',
        'preco': 'A partir de R$ 59,90/mês (segundo reportagem pública; confira no site oficial)',
        'tabela': [
            ('Plano alimentar no app do aluno', True, True),
            ('Prescrição de treino no mesmo app', True, False),
            ('Nutricionista e personal na mesma conta', True, False),
            ('IA que calcula macros pela foto do prato', True, 'Não informado'),
            ('Agenda de atendimentos', True, True),
            ('Antropometria e avaliação física', True, True),
            ('Plano grátis', 'Até 5 alunos, sem prazo', 'Não informado'),
        ],
        'melhor_eles': [
            'Foco total em nutrição clínica, com recursos de consultório mais completos.',
            'Chat e videoconferência com o paciente.',
            'Ferramenta conhecida e usada por muitos nutricionistas.',
        ],
        'melhor_nos': [
            'Dieta e treino no mesmo app do aluno: o paciente não precisa de um app para cada profissional.',
            'Nutricionista e personal na mesma conta, cada um cuidando da sua parte.',
            'Até 5 alunos grátis para sempre.',
        ],
        'para_eles': 'Nutricionista que atende só nutrição clínica e precisa de recursos avançados de consultório.',
        'para_nos': 'Nutricionista que trabalha junto com personal trainer, ou estúdio e consultoria que atendem treino e dieta.',
        'fontes': [('Site oficial do Dietbox', 'https://dietbox.me/pt-BR'),
                   ('Projeto Draft: reportagem sobre o Dietbox', 'https://www.projetodraft.com/o-dietbox-quer-digitalizar-a-relacao-nutricionista-paciente/')],
    },
}


@comparar_bp.route('/comparar')
def hub():
    return render_template('comparar.html', c=None, todos=CONCORRENTES, revisado=REVISADO)


@comparar_bp.route('/comparar/<slug>')
def pagina(slug):
    c = CONCORRENTES.get(slug)
    if not c:
        abort(404)
    return render_template('comparar.html', c=c, slug=slug, todos=CONCORRENTES, revisado=REVISADO)
