import uuid

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from config.comum import apagar_depois, e_id

from . import contato


class Usuario(AbstractUser):
    """Usuário do portal."""

    pode_modelos_3d = models.BooleanField("cuida da biblioteca 3D", default=False)
    pode_infografico = models.BooleanField(
        "edita os números do infográfico", default=False
    )
    deve_trocar_senha = models.BooleanField("precisa trocar a senha", default=False)
    # Entra no hash da sessão: aumentar o número encerra todas as sessões abertas.
    versao_sessao = models.PositiveIntegerField(
        "versão da sessão", default=0, editable=False
    )

    class Meta(AbstractUser.Meta):
        verbose_name = "usuário"
        verbose_name_plural = "usuários"

    def check_password(self, raw_password):
        """Como o do Django, mas só atualiza o hash se a senha ainda for a lida.

        Sem isso, uma entrada em andamento gravaria a senha antiga por cima da que
        acabou de ser redefinida.
        """
        lida = self.password

        def atualizar_hash(senha):
            nova = make_password(senha)
            if (
                type(self)
                .objects.filter(pk=self.pk, password=lida)
                .update(password=nova)
            ):
                self.password = nova

        return check_password(raw_password, lida, atualizar_hash)

    def get_session_auth_hash(self):
        return f"{self.versao_sessao}:{super().get_session_auth_hash()}"

    def get_session_auth_fallback_hash(self):
        for antigo in super().get_session_auth_fallback_hash():
            yield f"{self.versao_sessao}:{antigo}"


class TentativaErrada(models.Model):
    """Senha errada, ou ainda sendo conferida. Vale por 15 minutos."""

    # HMAC do nome de usuário em minúsculas, e não o nome.
    conta = models.CharField("conta", max_length=64)
    endereco = models.CharField("endereço", max_length=45)
    quando = models.DateTimeField("quando", default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "tentativa errada"
        verbose_name_plural = "tentativas erradas"
        indexes = [
            models.Index(fields=["conta", "endereco", "quando"], name="tentativa_conta")
        ]

    def __str__(self):
        return f"Tentativa em {self.quando:%d/%m/%Y %H:%M}"


class Secao(models.Model):
    slug = models.SlugField("identificador", unique=True)
    nome = models.CharField("nome", max_length=60)

    class Meta:
        ordering = ["nome"]
        verbose_name = "seção"
        verbose_name_plural = "seções"

    def __str__(self):
        return self.nome


class Vinculo(models.Model):
    """Um papel que a pessoa tem em uma seção."""

    class Papel(models.TextChoices):
        ADMINISTRADOR = "administrador", "Administrador de seção"
        ARTESAO = "artesao", "Artesão"
        GUIA = "guia", "Guia"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="vinculos",
        verbose_name="pessoa",
    )
    papel = models.CharField("papel", max_length=20, choices=Papel.choices)
    secao = models.ForeignKey(Secao, on_delete=models.PROTECT, verbose_name="seção")

    class Meta:
        ordering = ["secao__nome", "papel"]
        verbose_name = "vínculo"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "papel", "secao"], name="vinculo_unico"
            )
        ]

    def __str__(self):
        return f"{self.get_papel_display()} ({self.secao})"

    @property
    def tem_perfil(self):
        return self.papel in (self.Papel.ARTESAO, self.Papel.GUIA)


class Perfil(models.Model):
    """Dados públicos do artesão ou do guia. Só guarda o que foi aprovado."""

    CAMPOS_ENVIO = (
        "nome_publico",
        "apresentacao",
        "telefone",
        "endereco",
        "publicar_endereco",
        "redes",
        "email_publico",
        "whatsapp",
        "cidade",
        "foto",
    )

    vinculo = models.OneToOneField(
        Vinculo, on_delete=models.CASCADE, related_name="perfil"
    )
    nome_publico = models.CharField("nome público", max_length=120, blank=True)
    apresentacao = models.TextField("apresentação", max_length=2000, blank=True)
    telefone = models.CharField("telefone", max_length=20, blank=True)
    # Só do artesão. Nas telas públicas, use `endereco_publico`.
    endereco = models.CharField("endereço", max_length=200, blank=True)
    publicar_endereco = models.BooleanField("publicar endereço", default=False)
    redes = models.JSONField("redes", default=list, blank=True)
    # Só do artesão. Nunca é preenchido com o e-mail da conta.
    email_publico = models.EmailField("e-mail público", max_length=254, blank=True)
    whatsapp = models.CharField("WhatsApp", max_length=20, blank=True)
    # Separada do endereço, que só é público com a opção ligada.
    cidade = models.CharField("cidade", max_length=80, blank=True)
    # Só do guia: o `id` da `FotoDePerfil`, ou vazio. A do artesão é do portfólio.
    foto = models.CharField("foto", max_length=36, blank=True)

    class Meta:
        verbose_name = "perfil"
        verbose_name_plural = "perfis"

    def __str__(self):
        return f"Perfil de {self.vinculo.usuario.get_username()}"

    @property
    def endereco_publico(self):
        return self.endereco if self.publicar_endereco else ""

    @property
    def ligacao(self):
        return contato.ligacao(self.telefone)

    # Pontos de extensão que o app `aprovacao` usa.

    def conferir_envio(self, dados):
        """Só confere o que veio: um envio antigo pode não ter o contato."""
        for campo in ("telefone", "endereco", "email_publico", "whatsapp", "cidade"):
            if not isinstance(dados.get(campo, ""), str):
                raise ValidationError("Há um dado de contato inválido.")
        for campo, nome in (("telefone", "telefone"), ("whatsapp", "WhatsApp")):
            numero = dados.get(campo)
            if numero and contato.telefone_padrao(numero) != numero:
                raise ValidationError(f"O {nome} está fora do padrão.")
        artesao = self.vinculo.papel == Vinculo.Papel.ARTESAO
        do_artesao = ("email_publico", "whatsapp", "cidade")
        if any(dados.get(c) for c in do_artesao) and not artesao:
            raise ValidationError(
                "Só o perfil de artesão tem e-mail, WhatsApp e cidade."
            )
        publicar = dados.get("publicar_endereco", self.publicar_endereco)
        if not isinstance(publicar, bool):
            raise ValidationError("Há um dado de contato inválido.")
        endereco = dados.get("endereco", self.endereco)
        if (endereco or publicar) and not artesao:
            raise ValidationError("Só o perfil de artesão tem endereço.")
        if publicar and not endereco:
            raise ValidationError("Não há endereço para publicar.")
        contato.sem_invisiveis(dados.get("endereco", ""))
        contato.validar_links(dados.get("redes", []))
        self._conferir_foto(dados.get("foto", ""))

    def _conferir_foto(self, foto):
        if foto == "":
            return
        if self.vinculo.papel != Vinculo.Papel.GUIA:
            raise ValidationError("Só o perfil de guia tem foto.")
        if not e_id(foto) or not self.fotos.filter(pk=foto).exists():
            raise ValidationError("A foto não é deste perfil.")

    def limpar_apos_envio(self):
        """O envio decidido não guarda telefone nem endereço. A foto que não está
        no aprovado nem no envio pendente é apagada.
        """
        from aprovacao.models import Envio

        envios = Envio.objects.filter(
            tipo__app_label="contas", tipo__model="perfil", alvo_id=self.pk
        )
        envios.exclude(situacao=Envio.Situacao.PENDENTE).update(dados={})
        em_uso = {self.foto} | {
            envio.dados.get("foto")
            for envio in envios.filter(situacao=Envio.Situacao.PENDENTE)
        }
        self.fotos.exclude(pk__in=[foto for foto in em_uso if e_id(foto)]).delete()

    def mostrar_na_fila(self, campo, valor):
        if campo == "redes":
            return "catalogo/_fila_links.html", contato.para_mostrar(valor)
        if campo == "publicar_endereco":
            return "painel/_fila_sim_nao.html", valor
        if campo == "foto":
            return "painel/_fila_foto.html", valor if e_id(valor) else ""
        return None


def _nome_da_foto(instancia, nome_original):
    return f"guias/{uuid.uuid4().hex}.jpg"


class FotoDePerfil(models.Model):
    """O arquivo da foto do guia. O nome enviado não é guardado."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name="fotos")
    arquivo = models.FileField("arquivo", upload_to=_nome_da_foto)
    criado_em = models.DateTimeField("enviada em", auto_now_add=True)

    class Meta:
        verbose_name = "foto de perfil"
        verbose_name_plural = "fotos de perfil"

    def __str__(self):
        return str(self.pk)


@receiver(post_delete, sender=FotoDePerfil)
def _apagar_do_disco(sender, instance, **kwargs):
    """Vale também para a exclusão em cascata."""
    apagar_depois(instance.arquivo)
