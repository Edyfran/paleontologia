from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    UsernameField,
)
from django.core.exceptions import PermissionDenied
from django.core.validators import MaxLengthValidator
from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from catalogo import imagens
from registro.servicos import registrar

from . import bloqueio, contato, permissoes
from .models import Perfil, Secao, Usuario, Vinculo

# Quem fez o cadastro ainda conhece a senha provisória e herdaria o poder dado.
SENHA_PROVISORIA = (
    "Esta pessoa ainda usa a senha provisória. "
    "Ela precisa entrar e trocar a senha antes de receber esta permissão."
)


class Acessivel:
    """Põe as classes do daisyUI e liga cada campo à sua mensagem."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            componente = campo.widget
            if isinstance(componente, forms.CheckboxInput):
                classe = "checkbox"
            elif isinstance(componente, forms.Select):
                classe = "select w-full"
            elif isinstance(componente, forms.FileInput):
                classe = "file-input w-full"
            elif isinstance(componente, forms.Textarea):
                classe = "textarea min-h-40 w-full"
            else:
                classe = "input w-full"
            componente.attrs["class"] = classe

    def full_clean(self):
        super().full_clean()
        for nome in self.errors:
            if nome not in self.fields:
                continue
            campo = self[nome]
            atributos = campo.field.widget.attrs
            descricao = [f"{campo.auto_id}_erro"]
            if campo.help_text:
                descricao.insert(0, f"{campo.auto_id}_helptext")
            atributos["aria-invalid"] = "true"
            atributos["aria-describedby"] = " ".join(descricao)


class Entrada(Acessivel, AuthenticationForm):
    error_messages = {
        "invalid_login": "Usuário ou senha incorretos. Confira e tente de novo.",
        "inactive": "Usuário ou senha incorretos. Confira e tente de novo.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nome de usuário"
        self.fields["password"].label = "Senha"

    @sensitive_variables()
    def clean(self):
        nome = self.cleaned_data.get("username")
        # Formulário incompleto não conta como tentativa.
        if not nome or not self.cleaned_data.get("password"):
            return super().clean()
        tentativa = bloqueio.reservar(self.request, nome)
        if tentativa is None:
            raise forms.ValidationError(bloqueio.MENSAGEM, code="bloqueada")
        # Senha errada lança o erro aqui, e a reserva fica contando.
        dados = super().clean()
        bloqueio.acertou(tentativa)
        return dados


class TrocaDeSenha(Acessivel, PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Senha atual"
        self.fields["new_password1"].label = "Senha nova"
        self.fields["new_password2"].label = "Repita a senha nova"

    def clean(self):
        dados = super().clean()
        atual, nova = dados.get("old_password"), dados.get("new_password1")
        if atual and nova and atual == nova:
            self.add_error(
                "new_password1", "A senha nova precisa ser diferente da atual."
            )
        return dados

    def save(self, commit=True):
        anterior = self.user.password
        usuario = super().save(commit=False)
        usuario.deve_trocar_senha = False
        if commit:
            # Só estes campos: gravar a linha toda desfaria uma desativação
            # feita enquanto a pessoa trocava a senha.
            with transaction.atomic():
                atual = Usuario.objects.select_for_update(no_key=True).get(
                    pk=usuario.pk
                )
                # Redefinida pelo painel no meio da troca: a redefinição vale.
                if (
                    atual.versao_sessao != usuario.versao_sessao
                    and atual.password != anterior
                ):
                    raise PermissionDenied
                usuario.save(update_fields=["password", "deve_trocar_senha"])
                # Só a própria pessoa troca a senha aqui: ela é quem fez.
                registrar(usuario, "alterou", usuario.get_username())
        return usuario


class PapelNaSecao(Acessivel, forms.Form):
    """Campos `papel` e `secao`, só com o que a pessoa pode cadastrar."""

    papel = forms.ChoiceField(label="Papel")
    secao = forms.ChoiceField(
        label="Seção",
        help_text="Artesão fica na seção Artesãos, e guia na seção Turismo.",
    )

    def __init__(self, autor, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.permitidos = permissoes.cadastros_permitidos(autor)
        papeis = {papel for papel, _ in self.permitidos}
        secoes = {secao for _, secao in self.permitidos}
        vazio = [("", "Escolha...")]
        self.fields["papel"].choices = vazio + [
            (valor, rotulo)
            for valor, rotulo in Vinculo.Papel.choices
            if valor in papeis
        ]
        self.fields["secao"].choices = vazio + [
            (s.slug, s.nome) for s in Secao.objects.filter(slug__in=secoes)
        ]

    def clean(self):
        dados = super().clean()
        papel, secao = dados.get("papel"), dados.get("secao")
        if papel and secao and (papel, secao) not in self.permitidos:
            self.add_error("secao", "Este papel não existe nesta seção.")
        return dados


def campo_de_senha_provisoria():
    return forms.CharField(
        label="Senha provisória",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=(
            "Pelo menos 8 caracteres, não só números. "
            "A pessoa é obrigada a trocar assim que entrar."
        ),
    )


class RedefinicaoDeSenha(Acessivel, forms.Form):
    senha = campo_de_senha_provisoria()

    def __init__(self, pessoa, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pessoa = pessoa

    @sensitive_variables("senha")
    def clean_senha(self):
        # Não compara com a senha atual: a resposta revelaria a senha da pessoa.
        senha = self.cleaned_data["senha"]
        password_validation.validate_password(senha, self.pessoa)
        return senha


class CadastroDePessoa(PapelNaSecao):
    username = UsernameField(
        label="Nome de usuário",
        max_length=150,
        validators=Usuario._meta.get_field("username").validators,
        help_text="É o que a pessoa digita para entrar. Sem espaços.",
    )
    first_name = forms.CharField(label="Nome", max_length=150)
    last_name = forms.CharField(label="Sobrenome", max_length=150)
    senha = campo_de_senha_provisoria()

    field_order = ["first_name", "last_name", "username", "senha", "papel", "secao"]

    def clean_username(self):
        username = self.cleaned_data["username"]
        if Usuario.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(
                "Já existe uma pessoa com este nome de usuário. "
                "Para dar outro papel a ela, use “Dar outro papel”."
            )
        return username

    def clean(self):
        dados = super().clean()
        if senha := dados.get("senha"):
            pessoa = Usuario(
                username=dados.get("username", ""),
                first_name=dados.get("first_name", ""),
                last_name=dados.get("last_name", ""),
            )
            try:
                password_validation.validate_password(senha, pessoa)
            except forms.ValidationError as erro:
                self.add_error("senha", erro)
        return dados


class OutroPapel(PapelNaSecao):
    username = UsernameField(
        label="Nome de usuário",
        max_length=150,
        help_text="De uma pessoa já cadastrada. A senha e os dados não mudam.",
    )

    field_order = ["username", "papel", "secao"]

    def clean(self):
        dados = super().clean()
        if username := dados.get("username"):
            pessoa = Usuario.objects.filter(username=username).first()
            if pessoa is None:
                self.add_error("username", "Não há ninguém com este nome de usuário.")
                return dados
            dados["pessoa"] = pessoa
            repetido = pessoa.vinculos.filter(
                papel=dados.get("papel"), secao__slug=dados.get("secao")
            )
            if repetido.exists():
                self.add_error("papel", "Esta pessoa já tem este papel.")
            if (
                pessoa.deve_trocar_senha
                and dados.get("papel") == Vinculo.Papel.ADMINISTRADOR
            ):
                self.add_error("username", SENHA_PROVISORIA)
        return dados


class Permissoes(Acessivel, forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ["pode_modelos_3d", "pode_infografico", "is_active"]
        labels = {
            "pode_modelos_3d": "Pode cadastrar modelos na biblioteca 3D",
            "pode_infografico": "Pode alterar os números do infográfico",
            "is_active": "Conta ativa (pode entrar no painel)",
        }
        help_texts = {"is_active": "Desmarque para impedir a entrada desta pessoa."}

    def __init__(self, autor, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.autor = autor

    def clean_is_active(self):
        ativo = self.cleaned_data["is_active"]
        if not ativo and self.instance.pk == self.autor.pk:
            raise forms.ValidationError("Você não pode desativar a própria conta.")
        return ativo

    def clean(self):
        dados = super().clean()
        if self.instance.deve_trocar_senha:
            for campo in ("pode_modelos_3d", "pode_infografico"):
                if dados.get(campo) and campo in self.changed_data:
                    self.add_error(campo, SENHA_PROVISORIA)
        return dados


class TextoLongo(forms.CharField):
    """O navegador envia quebra de linha com 2 caracteres. Conta como 1."""

    def to_python(self, valor):
        return super().to_python(valor).replace("\r\n", "\n")


class EdicaoDePerfil(Acessivel, forms.Form):
    nome_publico = forms.CharField(
        label="Nome público",
        max_length=Perfil._meta.get_field("nome_publico").max_length,
        help_text="Como o seu nome deve aparecer no site. Até 120 caracteres.",
    )
    apresentacao = TextoLongo(
        label="Apresentação",
        required=False,
        widget=forms.Textarea,
        validators=[MaxLengthValidator(2000)],
        help_text="Conte quem você é e o que faz. Opcional, até 2.000 caracteres.",
    )
    telefone = forms.CharField(
        label="Telefone",
        required=False,
        max_length=30,
        widget=forms.TextInput(attrs={"type": "tel"}),
        help_text="Opcional, com DDD. Por exemplo: (83) 99999-0000.",
    )
    endereco = forms.CharField(
        label="Endereço",
        required=False,
        max_length=Perfil._meta.get_field("endereco").max_length,
        validators=[contato.sem_invisiveis],
        help_text=(
            "Opcional. Sem a opção abaixo, só você e quem aprova o cadastro o veem."
        ),
    )
    publicar_endereco = forms.BooleanField(
        label="Publicar o endereço no site",
        required=False,
        help_text=(
            "Se você trabalha em casa, isto mostra a todos onde você mora. "
            "Desmarcar tira o endereço do site na hora."
        ),
    )
    redes = TextoLongo(
        label="Redes e site",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=(
            "Opcional. Um endereço completo por linha, começando com https://. "
            f"No máximo {contato.LINKS_MAXIMOS}."
        ),
    )

    whatsapp = forms.CharField(
        label="WhatsApp",
        required=False,
        max_length=30,
        widget=forms.TextInput(attrs={"type": "tel"}),
        help_text="Opcional, com DDD. Por exemplo: (83) 99999-0000.",
    )
    email_publico = forms.EmailField(
        label="E-mail público",
        required=False,
        max_length=Perfil._meta.get_field("email_publico").max_length,
        help_text=(
            "Opcional. Aparece no site. O e-mail com que você entra no portal não "
            "é mostrado."
        ),
    )

    cidade = forms.CharField(
        label="Cidade",
        required=False,
        max_length=Perfil._meta.get_field("cidade").max_length,
        help_text="Opcional. Aparece no site. Por exemplo: Sousa - PB.",
    )
    foto = forms.FileField(
        label="Sua foto",
        required=False,
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        help_text=(
            "Opcional. A foto é pública: aparece no site para qualquer pessoa. Envie "
            "só uma foto sua. JPEG, PNG ou WebP, com até 10 MB. A localização gravada "
            "pelo celular é apagada."
        ),
    )
    remover_foto = forms.BooleanField(
        label="Remover a sua foto",
        required=False,
        help_text="A foto sai do site depois que aprovarem.",
    )

    field_order = [
        "nome_publico",
        "foto",
        "remover_foto",
        "apresentacao",
        "telefone",
        "whatsapp",
        "email_publico",
        "cidade",
    ]

    def __init__(self, *args, papel, tem_foto=False, **kwargs):
        super().__init__(*args, **kwargs)
        if papel != Vinculo.Papel.GUIA:
            del self.fields["foto"]
        if papel != Vinculo.Papel.GUIA or not tem_foto:
            del self.fields["remover_foto"]
        if papel != Vinculo.Papel.ARTESAO:
            for campo in (
                "endereco",
                "publicar_endereco",
                "email_publico",
                "whatsapp",
                "cidade",
            ):
                del self.fields[campo]

    def clean_telefone(self):
        telefone = self.cleaned_data["telefone"]
        return contato.telefone_padrao(telefone) if telefone else ""

    def clean_whatsapp(self):
        numero = self.cleaned_data["whatsapp"]
        return contato.telefone_padrao(numero) if numero else ""

    def clean(self):
        dados = super().clean()
        if dados.get("publicar_endereco") and dados.get("endereco") == "":
            self.add_error(
                "endereco", "Escreva o endereço ou desmarque a opção de publicar."
            )
        # Abrir a imagem é caro: só com o resto certo.
        if dados.get("foto") and not self.errors:
            try:
                # A miniatura basta: nenhuma tela mostra a foto grande.
                _, dados["foto"] = imagens.processar(dados["foto"], miniatura=True)
            except forms.ValidationError as erro:
                self.add_error("foto", erro)
        return dados

    def clean_redes(self):
        return contato.links_do_texto(self.cleaned_data["redes"])
