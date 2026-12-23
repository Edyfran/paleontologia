from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("artesanato/", views.artesanato, name="artesanato"),
    path("artesanato/catalogo.pdf", views.catalogo_pdf, name="pdf"),
    path("artesanato/imagens/<uuid:pk>/", views.imagem_publica, name="imagem_publica"),
    path(
        "artesanato/imagens/<uuid:pk>.jpg",
        views.arquivo_publico,
        name="arquivo_publico",
    ),
    path(
        "artesanato/imagens/<uuid:pk>/miniatura.jpg",
        views.miniatura_publica,
        name="miniatura_publica",
    ),
    path(
        "artesanato/creditos/<int:pk>.jpg",
        views.credito_publico,
        name="credito_publico",
    ),
    path("artesanato/<slug:slug>/", views.artesanato_categoria, name="categoria"),
    path(
        "artesanato/<slug:slug>/catalogo.pdf",
        views.catalogo_pdf,
        name="pdf_da_categoria",
    ),
    path("painel/categorias/", views.categorias, name="categorias"),
    path("painel/categorias/nova/", views.nova_categoria, name="nova_categoria"),
    path(
        "painel/categorias/<int:pk>/",
        views.renomear_categoria,
        name="renomear_categoria",
    ),
    path("painel/portfolio/<int:pk>/", views.portfolio, name="portfolio"),
    path(
        "painel/portfolio/<int:pk>/novo/", views.novo_portfolio, name="novo_portfolio"
    ),
    path("painel/imagens/<uuid:pk>/", views.imagem, name="imagem"),
    path("painel/catalogo/", views.creditos, name="creditos"),
    path("painel/catalogo/novo/", views.novo_credito, name="novo_credito"),
    path("painel/catalogo/<int:pk>/", views.editar_credito, name="editar_credito"),
    path(
        "painel/catalogo/<int:pk>/excluir/",
        views.excluir_credito,
        name="excluir_credito",
    ),
    path(
        "painel/catalogo/<int:pk>/imagem.jpg",
        views.imagem_de_credito,
        name="imagem_de_credito",
    ),
]
