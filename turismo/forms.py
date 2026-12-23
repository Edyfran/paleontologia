import re
from decimal import ROUND_HALF_UP, Decimal

from django import forms
from django.core.exceptions import BadRequest
from django.core.validators import MaxLengthValidator

from contas.forms import Acessivel, TextoLongo

from .models import (
    FAZER_MAXIMO,
    LOCAL_DESCRICAO_MAXIMA,
    PONTOS_MAXIMOS,
    PONTOS_MINIMOS,
    ROTEIRO_DESCRICAO_MAXIMA,
    Local,
)

_NUMERO = r"(-?[0-9]+(?:\.[0-9]+)?)"
_COORDENADAS = re.compile(rf"{_NUMERO}\s*,\s*{_NUMERO}")
_CASAS = Decimal("0.000001")
EXEMPLO = "-6.123456, -38.654321"

_KM_DIGITADA = re.compile(r"([0-9]{1,3})(?:[.,]([0-9]))?")
_CAMPO_DE_PONTO = re.compile(r"ponto-([1-9][0-9]{0,2})-(local|km|fazer)")
_ACAO = re.compile(r"adicionar|(subir|descer|remover)-([1-9][0-9]{0,2})")
# Folga sobre o máximo, para o erro aparecer. Mais que isso é pedido forjado.
_LINHAS_ACEITAS = PONTOS_MAXIMOS + 5


class FormularioDeLocal(Acessivel, forms.Form):
    nome = forms.CharField(
        label="Nome",
        max_length=Local._meta.get_field("nome").max_length,
        help_text="Aparece no site, mesmo com as coordenadas ocultas.",
    )
    tipo = forms.ChoiceField(
        label="Tipo", choices=[("", "Escolha..."), *Local.Tipo.choices]
    )
    descricao = TextoLongo(
        label="Descrição",
        required=False,
        widget=forms.Textarea,
        validators=[MaxLengthValidator(LOCAL_DESCRICAO_MAXIMA)],
        help_text=(
            "Opcional, até 3.000 caracteres. É pública, mesmo com as coordenadas "
            "ocultas: não escreva aqui como chegar a um lugar que deve ficar oculto."
        ),
    )
    coordenadas = forms.CharField(
        label="Coordenadas",
        max_length=80,
        help_text=(
            f"Latitude e longitude, como o Google Maps copia. Exemplo: {EXEMPLO}"
        ),
    )
    ocultar_coordenadas = forms.BooleanField(
        label="Ocultar as coordenadas do público", required=False
    )
    versao = forms.IntegerField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, local=None, **kwargs):
        if local:
            kwargs["initial"] = {
                "nome": local.nome,
                "tipo": local.tipo,
                "descricao": local.descricao,
                "coordenadas": f"{local.latitude:f}, {local.longitude:f}",
                "ocultar_coordenadas": local.ocultar_coordenadas,
                "versao": local.versao,
            }
        super().__init__(*args, **kwargs)

    def clean_coordenadas(self):
        erro = forms.ValidationError(
            "Escreva a latitude (de -90 a 90) e a longitude (de -180 a 180), "
            f"com ponto nas casas decimais. Exemplo: {EXEMPLO}"
        )
        achado = _COORDENADAS.fullmatch(self.cleaned_data["coordenadas"])
        if not achado:
            raise erro
        latitude, longitude = Decimal(achado[1]), Decimal(achado[2])
        if abs(latitude) > 90 or abs(longitude) > 180:
            raise erro
        return tuple(v.quantize(_CASAS, ROUND_HALF_UP) for v in (latitude, longitude))

    def campos_do_local(self):
        dados = dict(self.cleaned_data)
        dados.pop("versao")
        dados["latitude"], dados["longitude"] = dados.pop("coordenadas")
        return dados


# As linhas do roteiro são uma lista de (número, {"local", "km", "fazer"}).


def _linha(local="", km="", fazer=""):
    return {"local": local, "km": km, "fazer": fazer}


def linhas_do_post(dados):
    linhas = {}
    for nome, valor in dados.items():
        if achado := _CAMPO_DE_PONTO.fullmatch(nome):
            linhas.setdefault(int(achado[1]), _linha())[achado[2]] = valor
    if len(linhas) > _LINHAS_ACEITAS:
        raise BadRequest("Linhas demais.")
    return sorted(linhas.items()) or [(1, _linha())]


def linhas_do_conteudo(pontos):
    """Do que está gravado para o formulário. Um roteiro novo abre com duas."""
    linhas = [
        _linha(str(p["local"]), p["km"].replace(".", ",") if n else "", p["fazer"])
        for n, p in enumerate(pontos)
    ]
    return list(enumerate(linhas or [_linha(), _linha()], 1))


def e_mudanca_de_linhas(acao):
    return bool(_ACAO.fullmatch(acao))


def mudar_linhas(linhas, acao):
    """(linhas novas, número da linha a mostrar, aviso)."""
    achado = _ACAO.fullmatch(acao)
    numeros = [n for n, _ in linhas]
    valores = [v for _, v in linhas]
    foco, aviso = 1, ""
    if acao == "adicionar":
        if len(valores) < PONTOS_MAXIMOS:
            valores.append(_linha())
        else:
            aviso = f"São no máximo {PONTOS_MAXIMOS} pontos."
        foco = len(valores)
    elif int(achado[2]) in numeros:
        i = numeros.index(int(achado[2]))
        if achado[1] == "remover":
            del valores[i]
            valores = valores or [_linha()]
            foco = max(i, 1)
            aviso = "Ponto removido. Confira a quilometragem."
        else:
            j = i - 1 if achado[1] == "subir" else i + 1
            if 0 <= j < len(valores):
                valores[i], valores[j] = valores[j], valores[i]
                aviso = "A ordem mudou. Confira a quilometragem de cada ponto."
                i = j
            foco = i + 1
    return list(enumerate(valores, 1)), foco, aviso


class FormularioDeRoteiro(Acessivel, forms.Form):
    nome = forms.CharField(label="Nome do roteiro", max_length=120)
    descricao = TextoLongo(
        label="Descrição",
        required=False,
        widget=forms.Textarea,
        validators=[MaxLengthValidator(ROTEIRO_DESCRICAO_MAXIMA)],
        help_text="Opcional, até 2.000 caracteres.",
    )

    def __init__(self, locais, linhas, *args, **kwargs):
        """`locais` são pares (pk, nome): o formulário não recebe coordenadas."""
        super().__init__(*args, **kwargs)
        self.linhas = linhas
        escolhas = [("", "Escolha...")] + [(str(pk), nome) for pk, nome in locais]
        for posicao, (n, valores) in enumerate(linhas):
            self.fields[f"ponto-{n}-local"] = forms.ChoiceField(
                label="Local",
                required=False,
                choices=escolhas,
                initial=valores["local"],
                widget=forms.Select(attrs={"class": "select w-full"}),
            )
            # A do primeiro ponto não é pedida, mas não se perde se a linha descer.
            self.fields[f"ponto-{n}-km"] = forms.CharField(
                label="Quilômetros desde o ponto anterior",
                required=False,
                initial=valores["km"],
                widget=forms.HiddenInput
                if posicao == 0
                else forms.TextInput(
                    attrs={"class": "input w-full", "inputmode": "decimal"}
                ),
                help_text="Por estrada, de 0 a 999,9. Por exemplo: 12,5.",
            )
            self.fields[f"ponto-{n}-fazer"] = TextoLongo(
                label="O que fazer",
                required=False,
                initial=valores["fazer"],
                widget=forms.Textarea(
                    attrs={"class": "textarea w-full", "rows": 3},
                ),
                validators=[MaxLengthValidator(FAZER_MAXIMO)],
                help_text="Até 500 caracteres.",
            )

    def clean(self):
        dados = super().clean()
        pontos = []
        for posicao, (n, valores) in enumerate(self.linhas):
            local, km, fazer = (valores[c].strip() for c in ("local", "km", "fazer"))
            if not local and not fazer and (posicao == 0 or not km):
                continue
            if not local:
                self.add_error(f"ponto-{n}-local", "Escolha o local deste ponto.")
            if not fazer:
                self.add_error(f"ponto-{n}-fazer", "Diga o que fazer neste ponto.")
            gravada = "0.0"
            if pontos:
                if achado := _KM_DIGITADA.fullmatch(km):
                    gravada = f"{int(achado[1])}.{achado[2] or 0}"
                else:
                    self.add_error(
                        f"ponto-{n}-km",
                        "Digite a distância, de 0 a 999,9, com uma casa no máximo.",
                    )
            pontos.append(
                {
                    "local": dados.get(f"ponto-{n}-local"),
                    "km": gravada,
                    "fazer": dados.get(f"ponto-{n}-fazer"),
                }
            )
        if not PONTOS_MINIMOS <= len(pontos) <= PONTOS_MAXIMOS:
            self.add_error(
                None,
                f"O roteiro tem de {PONTOS_MINIMOS} a {PONTOS_MAXIMOS} pontos.",
            )
        if not self.errors:
            for ponto in pontos:
                ponto["local"] = int(ponto["local"])
            dados["pontos"] = pontos
        return dados

    def pontos(self):
        """Para o template: os campos de cada linha."""
        return [
            {
                "numero": n,
                "local": self[f"ponto-{n}-local"],
                "km": self[f"ponto-{n}-km"],
                "fazer": self[f"ponto-{n}-fazer"],
            }
            for n, _ in self.linhas
        ]

    def conteudo(self):
        return {c: self.cleaned_data[c] for c in ("nome", "descricao", "pontos")}
