from django.urls import path

from . import views

app_name = "dinotour"

urlpatterns = [
    path("dinotour/", views.lista, name="lista"),
    path("dinotour/fotos/<uuid:pk>.jpg", views.foto, name="foto"),
    path("dinotour/videos/<uuid:pk>.mp4", views.video, name="video"),
    path("dinotour/<slug:slug>/", views.sitio, name="sitio"),
    path("painel/dinotour/", views.painel, name="painel"),
    path("painel/dinotour/novo/", views.novo, name="novo"),
    path("painel/dinotour/<int:pk>/", views.editar, name="editar"),
    path("painel/dinotour/<int:pk>/excluir/", views.excluir, name="excluir"),
    path("painel/dinotour/<int:pk>/fotos/", views.enviar_foto, name="enviar_foto"),
    path("painel/dinotour/<int:pk>/videos/", views.criar_video, name="criar_video"),
    path("painel/dinotour/midias/<uuid:pk>/", views.midia, name="midia"),
    path(
        "painel/dinotour/midias/<uuid:pk>/excluir/",
        views.excluir_midia,
        name="excluir_midia",
    ),
    path("painel/dinotour/midias/<uuid:pk>/envio/", views.comecar, name="comecar"),
    path("painel/dinotour/envios/<uuid:pk>/", views.parte, name="parte"),
    path("painel/dinotour/envios/<uuid:pk>/cancelar/", views.cancelar, name="cancelar"),
    path(
        "painel/dinotour/versoes/<uuid:pk>/excluir/",
        views.excluir_versao,
        name="excluir_versao",
    ),
]
