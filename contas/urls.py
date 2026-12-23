from django.urls import path

from . import views

app_name = "contas"

urlpatterns = [
    path("entrar/", views.Entrar.as_view(), name="entrar"),
    path("sair/", views.Sair.as_view(), name="sair"),
    path("painel/", views.painel, name="painel"),
    path("painel/senha/", views.TrocarSenha.as_view(), name="senha"),
    path("painel/pessoas/", views.pessoas, name="pessoas"),
    path("painel/pessoas/nova/", views.nova_pessoa, name="nova_pessoa"),
    path("painel/pessoas/papel/", views.outro_papel, name="outro_papel"),
    path(
        "painel/pessoas/<int:pk>/permissoes/",
        views.permissoes_da_pessoa,
        name="permissoes",
    ),
    path(
        "painel/pessoas/<int:pk>/senha/",
        views.redefinir_senha,
        name="redefinir_senha",
    ),
    path(
        "painel/vinculos/<int:pk>/remover/",
        views.remover_vinculo,
        name="remover_vinculo",
    ),
    path("painel/perfil/<int:pk>/", views.perfil, name="perfil"),
    path(
        "painel/perfil/fotos/<uuid:pk>.jpg",
        views.foto_de_perfil,
        name="foto_de_perfil",
    ),
]
