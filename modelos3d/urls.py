from django.urls import path

from . import views

app_name = "modelos3d"

urlpatterns = [
    path("modelos-3d/", views.lista, name="lista"),
    path("modelos-3d/<slug:slug>/", views.pagina, name="pagina"),
    path("modelos-3d/<slug:slug>/leve.stl", views.leve, name="leve"),
    path("modelos-3d/<slug:slug>/original.stl", views.original, name="original"),
    path("painel/modelos/", views.painel, name="painel"),
    path("painel/modelos/novo/", views.novo, name="novo"),
    path("painel/modelos/<int:pk>/", views.editar, name="editar"),
    path("painel/modelos/<int:pk>/excluir/", views.excluir, name="excluir"),
]
