from django import forms
from django.core.validators import MaxLengthValidator

from config.comum import CampoDeCoordenadas
from contas.forms import Acessivel, TextoLongo

from .models import DESCRICAO_MAXIMA, TITULO_MAXIMO, Midia, Sitio


class FormularioDeSitio(Acessivel, forms.Form):
    nome = forms.CharField(
        label="Nome",
        max_length=Sitio._meta.get_field("nome").max_length,
        help_text="Aparece no site, mesmo com as coordenadas ocultas.",
    )
    descricao = TextoLongo(
        label="Descrição",
        required=False,
        widget=forms.Textarea,
        validators=[MaxLengthValidator(DESCRICAO_MAXIMA)],
        help_text=(
            "Opcional, até 5.000 caracteres. É pública, mesmo com as coordenadas "
            "ocultas: não escreva aqui como chegar a um lugar que deve ficar oculto."
        ),
    )
    coordenadas = CampoDeCoordenadas()
    ocultar_coordenadas = forms.BooleanField(
        label="Ocultar as coordenadas do público", required=False
    )
    versao = forms.IntegerField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, sitio=None, **kwargs):
        if sitio:
            kwargs["initial"] = {
                "nome": sitio.nome,
                "descricao": sitio.descricao,
                "coordenadas": f"{sitio.latitude:f}, {sitio.longitude:f}",
                "ocultar_coordenadas": sitio.ocultar_coordenadas,
                "versao": sitio.versao,
            }
        super().__init__(*args, **kwargs)

    def campos_do_sitio(self):
        dados = dict(self.cleaned_data)
        dados.pop("versao")
        dados["latitude"], dados["longitude"] = dados.pop("coordenadas")
        return dados


class FormularioDeTitulo(Acessivel, forms.Form):
    """Também é o formulário que cria o vídeo."""

    titulo = forms.CharField(
        label="Título",
        max_length=TITULO_MAXIMO,
        help_text=(
            "Aparece no site e é o que ouve quem não enxerga: diga o que se vê. "
            "Até 120 caracteres."
        ),
    )


class FormularioDeFoto(FormularioDeTitulo):
    tipo = forms.ChoiceField(
        label="Tipo de foto",
        choices=[
            ("", "Escolha..."),
            (Midia.Tipo.FOTO.value, "Foto normal"),
            (Midia.Tipo.FOTO_360.value, "Foto 360"),
        ],
    )
    foto = forms.FileField(
        label="Arquivo",
        widget=forms.FileInput,
        help_text=(
            "Normal: JPEG, PNG ou WebP até 10 MB. 360: JPEG equirretangular, com a "
            "metadata de 360 graus, até 40 MB."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["foto"].widget.attrs.update(
            {"class": "file-input w-full", "accept": "image/jpeg,image/png,image/webp"}
        )
