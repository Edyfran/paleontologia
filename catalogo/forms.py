from django import forms
from django.core.validators import MaxLengthValidator

from contas.forms import Acessivel, TextoLongo

from . import imagens
from .models import (
    DESCRICAO_MAXIMA,
    IMAGENS_DEMAIS,
    IMAGENS_MAXIMAS,
    LEGENDA_MAXIMA,
    LINKS_MAXIMOS,
    Categoria,
    validar_link,
)

LUGARES = (1, 2, 3)


class NomeDaCategoria(Acessivel, forms.Form):
    nome = forms.CharField(
        label="Nome da categoria",
        max_length=Categoria._meta.get_field("nome").max_length,
        help_text="Até 60 caracteres. Por exemplo: Xilogravura.",
    )

    def __init__(self, *args, categoria=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.categoria = categoria

    def clean_nome(self):
        nome = self.cleaned_data["nome"]
        if not any(letra.isalnum() for letra in nome):
            raise forms.ValidationError("Escreva um nome com letras ou números.")
        outras = Categoria.objects.filter(nome__iexact=nome)
        if self.categoria:
            outras = outras.exclude(pk=self.categoria.pk)
        if outras.exists():
            raise forms.ValidationError("Já existe uma categoria com este nome.")
        return nome


class NovoPortfolio(Acessivel, forms.Form):
    categoria = forms.ChoiceField(label="Categoria")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categoria"].choices = [("", "Escolha...")] + [
            (c.slug, c.nome) for c in Categoria.objects.all()
        ]


class EdicaoDePortfolio(Acessivel, forms.Form):
    descricao = TextoLongo(
        label="Descrição",
        widget=forms.Textarea,
        validators=[MaxLengthValidator(DESCRICAO_MAXIMA)],
        help_text="Conte sobre as suas peças. Até 2.000 caracteres.",
    )
    links = TextoLongo(
        label="Links",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=(
            "Opcional. Um endereço por linha, começando com http:// ou https://. "
            "No máximo 5."
        ),
    )

    def __init__(self, atuais, *args, **kwargs):
        """`atuais` são as imagens do envio pendente ou, sem ele, as aprovadas."""
        super().__init__(*args, **kwargs)
        self.atuais = atuais
        for item in atuais:
            self.fields[f"imagem-{item['id']}-descricao"] = forms.CharField(
                label="Descrição da imagem",
                required=False,
                max_length=LEGENDA_MAXIMA,
                initial=item["descricao"],
                widget=forms.TextInput(attrs={"class": "input w-full"}),
            )
            self.fields[f"imagem-{item['id']}-remover"] = forms.BooleanField(
                label="Remover esta imagem",
                required=False,
                widget=forms.CheckboxInput(attrs={"class": "checkbox"}),
            )
        for n in LUGARES:
            self.fields[f"nova-{n}-arquivo"] = forms.FileField(
                label="Arquivo",
                required=False,
                widget=forms.FileInput(
                    attrs={
                        "class": "file-input w-full",
                        "accept": "image/jpeg,image/png,image/webp",
                    }
                ),
            )
            self.fields[f"nova-{n}-descricao"] = forms.CharField(
                label="Descrição da imagem nova",
                required=False,
                widget=forms.TextInput(
                    attrs={"class": "input w-full", "maxlength": LEGENDA_MAXIMA}
                ),
            )

    def clean_links(self):
        texto = self.cleaned_data["links"]
        links = [linha.strip() for linha in texto.split("\n") if linha.strip()]
        if len(links) > LINKS_MAXIMOS:
            raise forms.ValidationError(f"São no máximo {LINKS_MAXIMOS} links.")
        for link in links:
            validar_link(link)
        return links

    def clean(self):
        dados = super().clean()
        lugares = [n for n in LUGARES if dados.get(f"nova-{n}-arquivo")]
        for n in lugares:
            if len(dados.get(f"nova-{n}-descricao", "")) > LEGENDA_MAXIMA:
                self.add_error(f"nova-{n}-descricao", "Use até 300 caracteres.")
        ficam = [i for i in self.atuais if not dados.get(f"imagem-{i['id']}-remover")]
        if len(ficam) + len(lugares) > IMAGENS_MAXIMAS:
            self.add_error(None, IMAGENS_DEMAIS)
        # Abrir a imagem é caro: só com o resto certo.
        if self.errors:
            return dados
        novas = []
        for n in lugares:
            arquivo = dados[f"nova-{n}-arquivo"]
            legenda = dados.get(f"nova-{n}-descricao", "")
            try:
                novas.append((f"nova-{n}", imagens.processar(arquivo), legenda))
            except forms.ValidationError as erro:
                self.add_error(f"nova-{n}-arquivo", erro)
        dados["novas"] = novas
        return dados

    def blocos(self):
        """Para o template: cada imagem atual com os campos dela."""
        escolhida = self.data.get("principal") or next(
            (item["id"] for item in self.atuais if item["principal"]), ""
        )
        return [
            {
                "id": item["id"],
                "legenda": item["descricao"],
                "descricao": self[f"imagem-{item['id']}-descricao"],
                "remover": self[f"imagem-{item['id']}-remover"],
                "principal": item["id"] == escolhida,
            }
            for item in self.atuais
        ]

    def lugares(self):
        return [
            {
                "numero": n,
                "valor": f"nova-{n}",
                "arquivo": self[f"nova-{n}-arquivo"],
                "descricao": self[f"nova-{n}-descricao"],
                "principal": self.data.get("principal") == f"nova-{n}",
            }
            for n in LUGARES
        ]
