"""Páginas de conteúdo da vitrine (para aparecer na busca): app para personal, app para nutricionista e as
calculadoras públicas. Todas estão em traducao.PAGINAS: saem traduzidas em /<idioma>/..., entram no sitemap,
no llms-full.txt e nas métricas do site."""
from flask import Blueprint, render_template

conteudo_bp = Blueprint('conteudo', __name__)

PAGINAS_CONTEUDO = {
    '/app-para-personal-trainer': 'pg_app_personal.html',
    '/app-para-nutricionista': 'pg_app_nutri.html',
    '/calculadora/gasto-calorico': 'pg_calc_gasto.html',
    '/calculadora/gordura-corporal': 'pg_calc_gordura.html',
    '/guias/como-montar-plano-alimentar': 'pg_guia_dieta.html',
    '/guias/ficha-de-treino-abc': 'pg_guia_abc.html',
}


def _rota(caminho, template):
    def pagina():
        return render_template(template)
    pagina.__name__ = 'pg_' + caminho.strip('/').replace('/', '_').replace('-', '_')
    conteudo_bp.add_url_rule(caminho, pagina.__name__, pagina)


for _c, _t in PAGINAS_CONTEUDO.items():
    _rota(_c, _t)
