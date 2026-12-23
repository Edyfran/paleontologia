from django import forms
from django.core.validators import MaxLengthValidator
from django.db.models import Count

from contas.contato import links_do_texto
from contas.forms import Acessivel, TextoLongo

from . import imagens
from .models import (
    DESCRICAO_MAXIMA,
    IMAGENS_DEMAIS,
    IMAGENS_MAXIMAS,
    LEGENDA_MAXIMA,
    Categoria,
    Credito,
)

LUGARES = (1, 2, 3)


def _cor_menos_usada():
    """A primeira da lista entre as que menos categorias têm."""
    usos = dict(Categoria.objects.values_list("cor").annotate(Count("pk")))
    return min(Categoria.Cor.values, key=lambda cor: usos.get(cor, 0))


class DadosDaCategoria(Acessivel, forms.Form):
    nome = forms.CharField(
        label="Nome da categoria",
        max_length=Categoria._meta.get_field("nome").max_length,
        help_text="Até 60 caracteres. Por exemplo: Xilogravura.",
    )

    cor = forms.ChoiceField(
        label="Cor",
        choices=Categoria.Cor,
        help_text="Aparece junto do nome, no site e no PDF.",
    )

    tecnicas = forms.CharField(
        label="Técnicas",
        required=False,
        max_length=Categoria._meta.get_field("tecnicas").max_length,
        help_text=(
            "Opcional, separadas por vírgulas. Por exemplo: Crochê, Macramê. "
            "Até 200 caracteres."
        ),
    )

    def __init__(self, *args, categoria=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.categoria = categoria
        if categoria:
            self.initial = {
                c: getattr(categoria, c) for c in ("nome", "cor", "tecnicas")
            }
        else:
            self.initial = {"cor": _cor_menos_usada()}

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

    def __init__(self, atuais, foto, *args, **kwargs):
        """`atuais` e `foto` são os do envio pendente ou, sem ele, os aprovados."""
        super().__init__(*args, **kwargs)
        self.atuais, self.foto = atuais, foto
        arquivo = forms.FileInput(
            attrs={
                "class": "file-input w-full",
                "accept": "image/jpeg,image/png,image/webp",
            }
        )
        caixa = forms.CheckboxInput(attrs={"class": "checkbox"})
        self.fields["foto-arquivo"] = forms.FileField(
            label="Sua foto",
            required=False,
            widget=arquivo,
            help_text=(
                "Opcional. A foto é pública: aparece no site e no PDF para qualquer "
                "pessoa."
            ),
        )
        if foto:
            self.fields["foto-remover"] = forms.BooleanField(
                label="Remover a sua foto", required=False, widget=caixa
            )
        for item in atuais:
            self.fields[f"imagem-{item['id']}-descricao"] = forms.CharField(
                label="Descrição da imagem",
                required=False,
                max_length=LEGENDA_MAXIMA,
                initial=item["descricao"],
                widget=forms.TextInput(attrs={"class": "input w-full"}),
            )
            self.fields[f"imagem-{item['id']}-remover"] = forms.BooleanField(
                label="Remover esta imagem", required=False, widget=caixa
            )
        for n in LUGARES:
            self.fields[f"nova-{n}-arquivo"] = forms.FileField(
                label="Arquivo", required=False, widget=arquivo
            )
            self.fields[f"nova-{n}-descricao"] = forms.CharField(
                label="Descrição da imagem nova",
                required=False,
                widget=forms.TextInput(
                    attrs={"class": "input w-full", "maxlength": LEGENDA_MAXIMA}
                ),
            )

    def clean_links(self):
        return links_do_texto(self.cleaned_data["links"])

    def _abrir(self, campo, arquivo):
        """O par (imagem, miniatura), ou None com o erro no campo."""
        try:
            return imagens.processar(arquivo, miniatura=True)
        except forms.ValidationError as erro:
            self.add_error(campo, erro)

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
        foto = dados.get("foto-arquivo")
        dados["foto"] = self._abrir("foto-arquivo", foto) if foto else None
        dados["novas"] = [
            (
                self._abrir(f"nova-{n}-arquivo", dados[f"nova-{n}-arquivo"]),
                dados.get(f"nova-{n}-descricao", ""),
            )
            for n in lugares
        ]
        return dados

    def blocos(self):
        """Para o template: cada imagem atual com os campos dela."""
        return [
            {
                "id": item["id"],
                "legenda": item["descricao"],
                "descricao": self[f"imagem-{item['id']}-descricao"],
                "remover": self[f"imagem-{item['id']}-remover"],
            }
            for item in self.atuais
        ]

    def lugares(self):
        return [
            {
                "numero": n,
                "arquivo": self[f"nova-{n}-arquivo"],
                "descricao": self[f"nova-{n}-descricao"],
            }
            for n in LUGARES
        ]

    def campos_da_foto(self):
        return [self[c] for c in ("foto-arquivo", "foto-remover") if c in self.fields]


class DadosDoCredito(Acessivel, forms.Form):
    grupo = forms.ChoiceField(label="Grupo", choices=Credito.Grupo)
    nome = forms.CharField(
        label="Nome",
        max_length=Credito._meta.get_field("nome").max_length,
        help_text="Da pessoa ou da instituição. Até 120 caracteres.",
    )
    ordem = forms.IntegerField(
        label="Ordem",
        min_value=0,
        max_value=999,
        help_text="De 0 a 999. O menor número aparece primeiro.",
    )
    imagem = forms.FileField(
        label="Imagem",
        required=False,
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        help_text="Opcional. Foto ou logomarca em JPEG, PNG ou WebP, com até 10 MB.",
    )
    remover_imagem = forms.BooleanField(label="Remover a imagem", required=False)

    def __init__(self, *args, credito=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["imagem"].widget.attrs["class"] = "file-input w-full"
        if credito:
            self.initial = {c: getattr(credito, c) for c in ("grupo", "nome", "ordem")}
        if not (credito and credito.imagem):
            del self.fields["remover_imagem"]

    def clean(self):
        dados = super().clean()
        # Abrir a imagem é caro: só com o resto certo.
        if not self.errors and dados.get("imagem"):
            try:
                dados["imagem"] = imagens.processar(dados["imagem"])
            except forms.ValidationError as erro:
                self.add_error("imagem", erro)
        return dados
