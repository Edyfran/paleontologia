from django import forms
from django.core.validators import MaxLengthValidator

from contas.forms import Acessivel, TextoLongo

from . import conversao
from .models import DESCRICAO_MAXIMA, Modelo


def _maximo(campo):
    return Modelo._meta.get_field(campo).max_length


class FormularioDeModelo(Acessivel, forms.Form):
    CAMPOS = ("nome", "descricao", "autor", "licenca")

    nome = forms.CharField(label="Nome", max_length=_maximo("nome"))
    descricao = TextoLongo(
        label="Descrição",
        required=False,
        widget=forms.Textarea,
        validators=[MaxLengthValidator(DESCRICAO_MAXIMA)],
        help_text="Opcional, até 3.000 caracteres.",
    )
    autor = forms.CharField(
        label="Autor",
        max_length=_maximo("autor"),
        help_text="Quem fez o modelo: pessoa, laboratório ou instituição.",
    )
    licenca = forms.ChoiceField(
        label="Licença",
        choices=[("", "Escolha..."), *Modelo.Licenca.choices],
        help_text="Só entra modelo que pode ser redistribuído.",
    )
    arquivo = forms.FileField(
        label="Arquivo STL",
        widget=forms.FileInput,
        help_text=(
            "STL binário ou em texto, até 100 MB. "
            "O envio de um modelo grande pode levar um minuto."
        ),
    )

    def __init__(self, *args, modelo=None, **kwargs):
        if modelo:
            kwargs["initial"] = {c: getattr(modelo, c) for c in self.CAMPOS}
        super().__init__(*args, **kwargs)
        arquivo = self.fields["arquivo"]
        arquivo.widget.attrs.update({"class": "file-input w-full", "accept": ".stl"})
        if modelo:
            arquivo.required = False
            arquivo.label = "Trocar o arquivo STL (opcional)"

    def clean(self):
        dados = super().clean()
        # Converter é caro: só com o resto certo.
        if not self.errors and dados.get("arquivo"):
            try:
                dados["leve"], dados["triangulos"] = conversao.gerar_leve(
                    dados["arquivo"]
                )
            except forms.ValidationError as erro:
                self.add_error("arquivo", erro)
        return dados

    def campos_do_modelo(self):
        return {c: self.cleaned_data[c] for c in self.CAMPOS}

    def arquivos(self):
        """Argumentos para os serviços; vazio quando nenhum arquivo foi enviado."""
        if not self.cleaned_data.get("arquivo"):
            return {}
        return {c: self.cleaned_data[c] for c in ("arquivo", "leve", "triangulos")}
