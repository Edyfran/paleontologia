from django.urls import include, path

urlpatterns = [
    path("", include("paginas.urls")),
    path("", include("contas.urls")),
    path("", include("modelos3d.urls")),
    path("", include("turismo.urls")),
    path("", include("acoes.urls")),
    path("", include("dinotour.urls")),
    path("painel/aprovacoes/", include("aprovacao.urls")),
    path("painel/registros/", include("registro.urls")),
    path("painel/", include("catalogo.urls")),
]
