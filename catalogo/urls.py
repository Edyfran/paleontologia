from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("categorias/", views.categorias, name="categorias"),
    path("categorias/nova/", views.nova_categoria, name="nova_categoria"),
    path("categorias/<int:pk>/", views.renomear_categoria, name="renomear_categoria"),
    path("portfolio/<int:pk>/", views.portfolio, name="portfolio"),
    path("portfolio/<int:pk>/novo/", views.novo_portfolio, name="novo_portfolio"),
    path("imagens/<uuid:pk>/", views.imagem, name="imagem"),
]
