import json

from django import forms
from django.core.validators import MaxLengthValidator
from django.utils import timezone

from contas.forms import Acessivel, TextoLongo

from .models import (
    DESCRICAO_MAXIMA,
    NUMEROS_MAXIMOS,
    RELATO_MAXIMO,
    Acao,
    Numero,
)

TRACOS_MAXIMOS = 100
PONTOS_POR_TRACO = 500
PONTOS_MAXIMOS = 5000
RAIO_MINIMO, RAIO_MAXIMO = 0.005, 0.25
# Folga grande sobre o maior envio válido.
_TEXTO_MAXIMO = 500_000

TRACOS_INVALIDOS = (
    "Não deu para ler o que foi pintado com o pincel. Pinte de novo. Nada foi gravado."
)


def _tamanho(campo):
    return Acao._meta.get_field(campo).max_length


class FormularioDeAcao(Acessivel, forms.Form):
    secao = forms.ChoiceField(label="Área")
    titulo = forms.CharField(label="Título", max_length=_tamanho("titulo"))
    data = forms.DateField(
        label="Data",
        help_text="Quando foi feito.",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    local = forms.CharField(label="Local", max_length=_tamanho("local"))
    relato = TextoLongo(
        label="Relato",
        widget=forms.Textarea(attrs={"rows": 10}),
        validators=[MaxLengthValidator(RELATO_MAXIMO)],
        help_text="O que foi feito. Até 10.000 caracteres.",
    )

    def __init__(self, *args, areas=None, **kwargs):
        """Sem `areas`, é a edição: a área não muda depois de criada."""
        super().__init__(*args, **kwargs)
        if areas is None:
            del self.fields["secao"]
        else:
            self.areas = {s.slug: s for s in areas}
            vazio = [("", "Escolha...")] if len(areas) > 1 else []
            self.fields["secao"].choices = vazio + [(s.slug, s.nome) for s in areas]

    def clean_data(self):
        data = self.cleaned_data["data"]
        if data > timezone.localdate():
            raise forms.ValidationError("A data não pode ser no futuro.")
        return data

    def campos_da_acao(self):
        return {c: self.cleaned_data[c] for c in ("titulo", "data", "local", "relato")}


def _numero_entre(valor, minimo, maximo):
    # `True` não é número, e NaN e infinito não passam na comparação.
    return type(valor) in (int, float) and minimo <= valor <= maximo


def ler_tracos(texto):
    """A lista de traços do pincel, ou `ValidationError`."""
    erro = forms.ValidationError(TRACOS_INVALIDOS)
    if not texto:
        return []
    if len(texto) > _TEXTO_MAXIMO:
        raise erro
    try:
        tracos = json.loads(texto)
    except (ValueError, RecursionError):
        raise erro from None
    if not isinstance(tracos, list) or len(tracos) > TRACOS_MAXIMOS:
        raise erro
    total = 0
    for traco in tracos:
        if not (isinstance(traco, dict) and set(traco) == {"pontos", "raio"}):
            raise erro
        pontos = traco["pontos"]
        if not (
            _numero_entre(traco["raio"], RAIO_MINIMO, RAIO_MAXIMO)
            and isinstance(pontos, list)
            and 1 <= len(pontos) <= PONTOS_POR_TRACO
            and all(
                isinstance(p, list)
                and len(p) == 2
                and all(_numero_entre(v, 0, 1) for v in p)
                for p in pontos
            )
        ):
            raise erro
        total += len(pontos)
    if total > PONTOS_MAXIMOS:
        raise erro
    return tracos


class FormularioDeBorrao(Acessivel, forms.Form):
    """Os campos `rosto-<n>`, um por rosto achado, entram em `__init__`."""

    tracos = forms.CharField(required=False, widget=forms.HiddenInput)
    descricao = TextoLongo(
        label="Descrição da foto",
        widget=forms.Textarea(attrs={"rows": 2, "maxlength": DESCRICAO_MAXIMA}),
        validators=[MaxLengthValidator(DESCRICAO_MAXIMA)],
        help_text=(
            "Diga o que aparece, para quem não enxerga a imagem. Até 300 caracteres."
        ),
    )
    sem_crianca = forms.BooleanField(
        label="Confirmo que nenhum rosto de criança aparece nesta foto",
        error_messages={"required": "Sem esta confirmação a foto não vai ao site."},
    )

    def __init__(self, foto, *args, **kwargs):
        kwargs.setdefault("initial", {"descricao": foto.descricao})
        super().__init__(*args, **kwargs)
        # A altura mínima das descrições longas não serve para uma frase.
        self.fields["descricao"].widget.attrs["class"] = "textarea w-full"
        self.numeros = range(1, len(foto.rostos) + 1)
        for n in self.numeros:
            self.fields[f"rosto-{n}"] = forms.BooleanField(
                label=f"Borrar o rosto {n}",
                required=False,
                # Todos começam marcados para borrar.
                initial=True,
                widget=forms.CheckboxInput(
                    attrs={"class": "checkbox checkbox-lg", "data-rosto": n}
                ),
            )
        self.fields["sem_crianca"].widget.attrs["class"] = "checkbox checkbox-lg"

    def clean_tracos(self):
        return ler_tracos(self.cleaned_data["tracos"])

    def marcados(self):
        """Os números marcados no envio, também os que a foto não tem mais."""
        numeros = []
        for nome in self.data:
            prefixo, _, n = nome.partition("-")
            if prefixo == "rosto" and n.isascii() and n.isdigit() and len(n) < 6:
                numeros.append(int(n))
        return numeros

    def tracos_para_mostrar(self):
        """Os traços que dá para desenhar de volta, depois de um erro."""
        if not self.is_bound:
            return []
        try:
            return ler_tracos(self.data.get("tracos", ""))
        except forms.ValidationError:
            return []


class FormularioDeNumeros(Acessivel, forms.Form):
    def __init__(self, numeros, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for n in range(1, NUMEROS_MAXIMOS + 1):
            atual = numeros[n - 1] if n <= len(numeros) else ("", "")
            for nome, rotulo, valor in zip(
                ("valor", "rotulo"), ("Valor", "Rótulo"), atual, strict=True
            ):
                maximo = Numero._meta.get_field(nome).max_length
                self.fields[f"numero-{n}-{nome}"] = forms.CharField(
                    label=rotulo,
                    required=False,
                    max_length=maximo,
                    initial=valor,
                    widget=forms.TextInput(
                        attrs={"class": "input w-full", "maxlength": maximo}
                    ),
                )

    def clean(self):
        dados = super().clean()
        numeros = []
        for n in range(1, NUMEROS_MAXIMOS + 1):
            nomes = f"numero-{n}-valor", f"numero-{n}-rotulo"
            # Campo com erro próprio não aparece em `dados`.
            if any(nome not in dados for nome in nomes):
                continue
            valor, rotulo = (dados[nome] for nome in nomes)
            if valor and rotulo:
                numeros.append((valor, rotulo))
            elif valor or rotulo:
                falta = nomes[1] if valor else nomes[0]
                self.add_error(
                    falta, "Preencha o valor e o rótulo, ou nenhum dos dois."
                )
        dados["numeros"] = numeros
        return dados

    def linhas(self):
        return [
            (n, self[f"numero-{n}-valor"], self[f"numero-{n}-rotulo"])
            for n in range(1, NUMEROS_MAXIMOS + 1)
        ]
