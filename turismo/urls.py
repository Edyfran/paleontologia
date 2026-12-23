from django.urls import path

from . import views

app_name = "turismo"

urlpatterns = [
    path("turismo/", views.locais, name="locais"),
    path("turismo/locais/<slug:slug>/", views.local, name="local"),
    path("turismo/roteiros/", views.roteiros, name="roteiros"),
    path("turismo/roteiros/<slug:slug>/", views.roteiro, name="roteiro"),
    path("turismo/guias/", views.guias, name="guias"),
    path("turismo/guias/fotos/<uuid:pk>.jpg", views.foto_do_guia, name="foto_do_guia"),
    path("painel/locais/", views.painel_locais, name="painel_locais"),
    path("painel/locais/novo/", views.novo_local, name="novo_local"),
    path("painel/locais/<int:pk>/", views.editar_local, name="editar_local"),
    path("painel/locais/<int:pk>/excluir/", views.excluir_local, name="excluir_local"),
    path("painel/roteiros/", views.painel_roteiros, name="painel_roteiros"),
    path("painel/roteiros/novo/", views.novo_roteiro, name="novo_roteiro"),
    path("painel/roteiros/<int:pk>/", views.editar_roteiro, name="editar_roteiro"),
    path("painel/roteiros/<int:pk>/guia/", views.marcar_roteiro, name="marcar_roteiro"),
    path(
        "painel/roteiros/<int:pk>/excluir/",
        views.excluir_roteiro,
        name="excluir_roteiro",
    ),
]
