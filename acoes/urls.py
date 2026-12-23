from django.urls import path

from . import views

app_name = "acoes"

urlpatterns = [
    path("acoes/", views.areas, name="areas"),
    path("acoes/fotos/<uuid:pk>.jpg", views.foto, name="foto"),
    path("acoes/<slug:secao>/", views.lista, name="lista"),
    path("acoes/<slug:secao>/<slug:slug>/", views.pagina, name="pagina"),
    path("painel/acoes/", views.painel, name="painel"),
    path("painel/acoes/nova/", views.nova, name="nova"),
    path("painel/acoes/<int:pk>/", views.editar, name="editar"),
    path("painel/acoes/<int:pk>/fotos/", views.enviar_fotos, name="enviar_fotos"),
    path("painel/acoes/<int:pk>/publicar/", views.publicar, name="publicar"),
    path("painel/acoes/<int:pk>/retirar/", views.retirar, name="retirar"),
    path("painel/acoes/<int:pk>/excluir/", views.excluir, name="excluir"),
    path("painel/acoes/fotos/<uuid:pk>/", views.borrar, name="borrar"),
    path("painel/acoes/fotos/<uuid:pk>/imagem.jpg", views.imagem, name="imagem"),
    path(
        "painel/acoes/fotos/<uuid:pk>/excluir/",
        views.excluir_foto,
        name="excluir_foto",
    ),
    path("painel/infografico/", views.infografico, name="infografico"),
]
