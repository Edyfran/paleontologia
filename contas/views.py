from django.contrib import messages
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST

from aprovacao import servicos as aprovacao
from aprovacao.models import Envio
from config.comum import entregar

from . import forms, permissoes, servicos
from .acesso import no_painel
from .models import FotoDePerfil, Perfil, Usuario, Vinculo


class Entrar(LoginView):
    authentication_form = forms.Entrada
    template_name = "registration/entrar.html"


class Sair(LogoutView):
    def post(self, request, *args, **kwargs):
        resposta = super().post(request, *args, **kwargs)
        messages.success(request, "Você saiu do painel.")
        return resposta


@method_decorator(no_painel, name="dispatch")
class TrocarSenha(PasswordChangeView):
    form_class = forms.TrocaDeSenha
    template_name = "painel/senha.html"
    success_url = reverse_lazy("contas:painel")

    def form_valid(self, form):
        resposta = super().form_valid(form)
        messages.success(self.request, "Senha trocada.")
        return resposta


@no_painel
def painel(request):
    return render(
        request,
        "painel/inicio.html",
        {"pendentes": aprovacao.pendentes_para(request.user).count()},
    )


@no_painel
def pessoas(request):
    if not permissoes.administra_alguma_secao(request.user):
        raise PermissionDenied
    portal = permissoes.administra_portal(request.user)
    vinculos = Vinculo.objects.select_related("secao")
    lista = Usuario.objects.order_by("first_name", "last_name", "username")
    if not portal:
        secoes = permissoes.secoes_administradas(request.user)
        vinculos = vinculos.filter(secao__in=secoes)
        lista = lista.filter(vinculos__secao__in=secoes).distinct()
    permitidos = set(permissoes.cadastros_permitidos(request.user))
    lista = list(
        lista.prefetch_related(
            Prefetch("vinculos", queryset=vinculos, to_attr="papeis")
        )
    )
    redefiniveis = permissoes.senhas_redefiniveis(request.user, lista)
    linhas = [
        {
            "pessoa": pessoa,
            "pode_redefinir": pessoa.pk in redefiniveis,
            "vinculos": [
                (v, (v.papel, v.secao.slug) in permitidos) for v in pessoa.papeis
            ],
        }
        for pessoa in lista
    ]
    return render(request, "painel/pessoas.html", {"linhas": linhas, "portal": portal})


def _formulario_de_papel(request, classe):
    """Formulário de cadastro ou de outro papel, já com a permissão conferida."""
    permitidos = permissoes.cadastros_permitidos(request.user)
    if not permitidos:
        raise PermissionDenied
    if request.method != "POST":
        return classe(request.user)
    # Um par que existe, mas que esta pessoa não pode dar, é recusado antes de
    # qualquer validação. Par que não existe vira erro no formulário.
    papel = request.POST.get("papel", "")
    secao = request.POST.get("secao", "")
    existe = (
        papel == Vinculo.Papel.ADMINISTRADOR
        or permissoes.SECAO_DO_PAPEL.get(papel) == secao
    )
    if existe and secao and not permissoes.pode_cadastrar(request.user, papel, secao):
        raise PermissionDenied
    return classe(request.user, request.POST)


@sensitive_post_parameters("senha")
@no_painel
def nova_pessoa(request):
    form = _formulario_de_papel(request, forms.CadastroDePessoa)
    if form.is_valid():
        campos = ("username", "first_name", "last_name", "senha", "papel", "secao")
        try:
            pessoa = servicos.cadastrar(
                quem=request.user, **{c: form.cleaned_data[c] for c in campos}
            )
        except IntegrityError:
            form.add_error("username", "Este nome de usuário acabou de ser usado.")
        else:
            messages.success(
                request,
                f"Cadastro de {pessoa.get_full_name()} feito. Entregue o nome de "
                "usuário e a senha provisória somente à própria pessoa.",
            )
            return redirect("contas:pessoas")
    return render(
        request,
        "painel/formulario.html",
        {"form": form, "titulo": "Cadastrar pessoa", "botao": "Cadastrar"},
    )


@no_painel
def outro_papel(request):
    form = _formulario_de_papel(request, forms.OutroPapel)
    if form.is_valid():
        pessoa = form.cleaned_data["pessoa"]
        try:
            vinculo = servicos.dar_papel(
                pessoa,
                form.cleaned_data["papel"],
                form.cleaned_data["secao"],
                request.user,
            )
        except IntegrityError:
            form.add_error("papel", "Esta pessoa já tem este papel.")
        except servicos.SenhaProvisoria:
            form.add_error("username", forms.SENHA_PROVISORIA)
        else:
            messages.success(request, f"{pessoa.username} agora é: {vinculo}.")
            return redirect("contas:pessoas")
    return render(
        request,
        "painel/formulario.html",
        {"form": form, "titulo": "Dar outro papel", "botao": "Dar o papel"},
    )


@no_painel
def permissoes_da_pessoa(request, pk):
    if not permissoes.administra_portal(request.user):
        raise PermissionDenied
    pessoa = get_object_or_404(Usuario, pk=pk)
    form = forms.Permissoes(
        request.user,
        request.POST if request.method == "POST" else None,
        instance=pessoa,
    )
    if form.is_valid():
        try:
            servicos.salvar_permissoes(request.user, pessoa, **form.cleaned_data)
        except servicos.SenhaProvisoria:
            form.add_error(None, forms.SENHA_PROVISORIA)
        else:
            messages.success(request, f"Permissões de {pessoa.username} salvas.")
            return redirect("contas:pessoas")
    return render(
        request,
        "painel/formulario.html",
        {
            "form": form,
            "titulo": f"Permissões de {pessoa.username}",
            "botao": "Salvar",
        },
    )


@sensitive_post_parameters("senha")
@no_painel
def redefinir_senha(request, pk):
    pessoa = get_object_or_404(Usuario, pk=pk)
    if not permissoes.pode_redefinir_senha(request.user, pessoa):
        raise PermissionDenied
    form = forms.RedefinicaoDeSenha(
        pessoa, request.POST if request.method == "POST" else None
    )
    if form.is_valid():
        servicos.redefinir_senha(request.user, pessoa, form.cleaned_data["senha"])
        messages.success(
            request,
            f"Senha de {pessoa.username} redefinida. Entregue a senha provisória "
            "somente à própria pessoa.",
        )
        return redirect("contas:pessoas")
    return render(
        request,
        "painel/formulario.html",
        {
            "form": form,
            "titulo": f"Redefinir a senha de {pessoa.username}",
            "botao": "Redefinir senha",
        },
    )


@no_painel
@require_POST
def remover_vinculo(request, pk):
    vinculo = get_object_or_404(
        Vinculo.objects.select_related("usuario", "secao"), pk=pk
    )
    if not permissoes.pode_cadastrar(request.user, vinculo.papel, vinculo.secao.slug):
        raise PermissionDenied
    texto = f"Papel retirado de {vinculo.usuario.username}: {vinculo}."
    servicos.remover_papel(vinculo, request.user)
    messages.success(request, texto)
    # Quem tirou o próprio papel pode não ter mais acesso à lista.
    if permissoes.administra_alguma_secao(request.user):
        return redirect("contas:pessoas")
    return redirect("contas:painel")


@no_painel
def perfil(request, pk):
    vinculo = get_object_or_404(Vinculo.objects.select_related("secao"), pk=pk)
    if vinculo.usuario_id != request.user.pk or not vinculo.tem_perfil:
        raise PermissionDenied
    publicado = Perfil.objects.filter(vinculo=vinculo).first()
    pendente = None
    if publicado:
        pendente = Envio.pendentes.do_alvo(publicado).filter(autor=request.user).first()
    conteudo = {campo: getattr(publicado, campo, "") for campo in Perfil.CAMPOS_ENVIO}
    if pendente:
        # O envio de antes do contato público não traz os campos novos.
        conteudo |= pendente.dados
    conteudo["redes"] = "\n".join(conteudo["redes"])
    form = forms.EdicaoDePerfil(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        # Sem a foto: o campo de arquivo devolveria o id dela como se fosse o envio.
        initial={c: v for c, v in conteudo.items() if c != "foto"},
        papel=vinculo.papel,
        tem_foto=bool(conteudo["foto"]),
    )
    if form.is_valid():
        try:
            dados = dict(form.cleaned_data)
            servicos.enviar_perfil(
                vinculo,
                request.user,
                foto=dados.pop("foto", None),
                remover_foto=dados.pop("remover_foto", False),
                dados=dados,
            )
        except (IntegrityError, aprovacao.AlvoInexistente):
            messages.error(request, "Este papel foi retirado. Nada foi enviado.")
            return redirect("contas:painel")
        messages.success(
            request,
            "Enviado para aprovação. O site só muda depois que aprovarem.",
        )
        return redirect("contas:perfil", pk=vinculo.pk)
    return render(
        request,
        "painel/perfil.html",
        {
            "form": form,
            "vinculo": vinculo,
            "publicado": publicado,
            "pendente": pendente,
        },
    )


@no_painel
@require_GET
def foto_de_perfil(request, pk):
    """A foto do guia, aprovada ou não."""
    foto = get_object_or_404(
        FotoDePerfil.objects.select_related("perfil__vinculo__secao"), pk=pk
    )
    vinculo = foto.perfil.vinculo
    if vinculo.usuario_id != request.user.pk and not permissoes.pode_aprovar(
        request.user, vinculo.secao.slug
    ):
        raise PermissionDenied
    return entregar(foto.arquivo, "image/jpeg")
