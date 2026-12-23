"""Mudança add-catalogo-artesaos, issue #6: e-mail público, WhatsApp e cidade.

Requisito "E-mail e WhatsApp do artesão" e a `cidade` do design.
"""

import pytest
from conftest import (
    artesao_no_site,
    atualizar_pdfs,
    categoria_com_cor,
    enviar_perfil,
    itens_do_log,
    novo_guia,
    perfil_de,
    personagem,
    texto_visivel,
    textos_de,
    vinculo_de,
)
from django.core.exceptions import ValidationError
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas", "midia")]

EMAIL = "atelie@example.org"
CONTA = "conta-de-acesso@example.com"
WHATSAPP = "(83) 98888-0000"
CIDADE = "Cajazeiras - PB"
CAMPOS = {
    "nome_publico": "Nome de exemplo",
    "apresentacao": "",
    "email_publico": EMAIL,
    "whatsapp": WHATSAPP,
    "cidade": CIDADE,
}


def envios():
    from aprovacao.models import Envio

    return Envio.objects


def tela(vinculo):
    return f"/painel/perfil/{vinculo.pk}/"


def entrar(client, **campos):
    usuario = personagem("artesao", **campos)
    client.force_login(usuario)
    return vinculo_de(usuario, "artesaos")


def decidir_ultimo(acao="aprovar"):
    from aprovacao import servicos

    getattr(servicos, acao)(envios().last(), personagem("portal"))


def contato_de(vinculo):
    perfil = perfil_de(vinculo)
    return perfil.email_publico, perfil.whatsapp


def test_email_publicado(client):
    """E-mail e WhatsApp do artesão, "E-mail publicado"."""
    vinculo = entrar(client)
    cat = categoria_com_cor()
    artesao_no_site(cat, usuario=vinculo.usuario)

    assert client.post(tela(vinculo), CAMPOS).status_code == 302
    assert contato_de(vinculo) == ("", "")
    assert EMAIL not in Client().get(f"/artesanato/{cat.slug}/").content.decode()
    fila = Client()
    fila.force_login(personagem("adm_artesaos"))
    proposto = texto_visivel(fila.get("/painel/aprovacoes/"))
    assert EMAIL in proposto and WHATSAPP in proposto
    decidir_ultimo()

    assert contato_de(vinculo) == (EMAIL, WHATSAPP)
    pagina = Client().get(f"/artesanato/{cat.slug}/").content.decode()
    assert f'href="mailto:{EMAIL}"' in pagina
    assert 'href="https://wa.me/5583988880000"' in pagina
    assert EMAIL not in str(itens_do_log()) and WHATSAPP not in str(itens_do_log())


def test_email_da_conta(client):
    """E-mail e WhatsApp do artesão, "E-mail da conta": nunca vai para o site."""
    from catalogo import pdf

    vinculo = entrar(client, email=CONTA)
    cat = categoria_com_cor()
    artesao_no_site(cat, usuario=vinculo.usuario)

    formulario = client.get(tela(vinculo)).content.decode()
    assert CONTA not in formulario, "o e-mail público não vem preenchido com o da conta"
    client.post(tela(vinculo), CAMPOS | {"email_publico": ""})
    decidir_ultimo()

    assert contato_de(vinculo)[0] == ""
    visitante = Client()
    for endereco in ("/artesanato/", f"/artesanato/{cat.slug}/"):
        pagina = visitante.get(endereco).content.decode()
        assert CONTA not in pagina and "mailto:" not in pagina, endereco
    assert CONTA not in textos_de(pdf.dados(cat))
    atualizar_pdfs()


def test_formulario_volta_com_email_e_whatsapp(client):
    """E-mail e WhatsApp do artesão: o formulário abre com o pendente ou o aprovado."""
    vinculo = entrar(client)
    client.post(tela(vinculo), CAMPOS)
    for _ in range(2):
        pagina = client.get(tela(vinculo)).content.decode()
        assert f'value="{EMAIL}"' in pagina and f'value="{WHATSAPP}"' in pagina
        if envios().filter(situacao="pendente").exists():
            decidir_ultimo()


def test_campos_opcionais_e_apagados(client):
    """E-mail e WhatsApp do artesão: os dois são opcionais; vazio, some."""
    vinculo = entrar(client)
    perfil_de(vinculo, email_publico=EMAIL, whatsapp=WHATSAPP)

    resposta = client.post(
        tela(vinculo), CAMPOS | {"email_publico": "", "whatsapp": ""}
    )

    assert resposta.status_code == 302
    decidir_ultimo()
    assert contato_de(vinculo) == ("", "")


def test_recusa_nao_publica(client):
    """E-mail e WhatsApp do artesão: passam por aprovação."""
    vinculo = entrar(client)
    client.post(tela(vinculo), CAMPOS)
    decidir_ultimo("recusar")
    assert contato_de(vinculo) == ("", "")


def test_whatsapp_no_padrao_do_telefone(client):
    """E-mail e WhatsApp do artesão (design: `whatsapp` como `telefone`)."""
    vinculo = entrar(client)
    client.post(tela(vinculo), CAMPOS | {"whatsapp": "+55 83 98888-0000"})
    assert envios().get().dados["whatsapp"] == WHATSAPP


@pytest.mark.parametrize(
    "campos",
    [
        {"email_publico": "sem-arroba"},
        {"email_publico": "a b@example.org"},
        {"email_publico": "a" * 250 + "@example.org"},
        {"email_publico": '"><script>@example.org'},
        {"whatsapp": "98888-0000"},
        {"whatsapp": "+1 212 555 0100"},
        {"whatsapp": "chame 83988880000"},
    ],
    ids=repr,
)
def test_email_e_whatsapp_invalidos(client, campos):
    """E-mail e WhatsApp do artesão (design: validação de cada campo)."""
    vinculo = entrar(client)
    resposta = client.post(tela(vinculo), CAMPOS | campos)
    assert resposta.status_code == 200
    assert 'aria-invalid="true"' in resposta.content.decode()
    assert not envios().exists()


@pytest.mark.parametrize(
    "dados",
    [
        {"email_publico": "sem-arroba"},
        {"email_publico": 1},
        {"whatsapp": "83988880000"},
        {"whatsapp": 83},
    ],
    ids=repr,
)
def test_servico_confere_email_e_whatsapp(dados):
    """E-mail e WhatsApp do artesão: o envio é conferido também fora da tela."""
    usuario = personagem("artesao")
    with pytest.raises(ValidationError):
        enviar_perfil(usuario, dados={"nome_publico": "x"} | dados)
    assert not envios().exists()


@pytest.mark.parametrize("campo", ["email_publico", "whatsapp", "cidade"])
def test_guia_nao_tem_email_nem_whatsapp(client, campo):
    """E-mail, WhatsApp e cidade (design: no perfil de guia, envio recusado)."""
    usuario, vinculo = novo_guia()
    client.force_login(usuario)

    assert f'name="{campo}"' not in client.get(tela(vinculo)).content.decode()
    client.post(tela(vinculo), CAMPOS)
    assert campo not in envios().get().dados
    envios().all().delete()
    with pytest.raises(ValidationError):
        enviar_perfil(usuario, "turismo", {campo: CAMPOS[campo]})
    assert not envios().exists()


def test_envio_antigo_nao_mexe_nos_campos_novos():
    """E-mail e WhatsApp do artesão (design: pendente sem os campos continua)."""
    usuario = personagem("artesao")
    vinculo = vinculo_de(usuario, "artesaos")
    perfil_de(vinculo, email_publico=EMAIL, whatsapp=WHATSAPP, cidade=CIDADE)
    enviar_perfil(usuario)

    decidir_ultimo()

    assert contato_de(vinculo) == (EMAIL, WHATSAPP)
    assert perfil_de(vinculo).cidade == CIDADE
    assert perfil_de(vinculo).nome_publico == "Nome proposto"


def test_aviso_fala_do_pdf(client):
    """E-mail e WhatsApp do artesão (design: aviso sobre o PDF já baixado)."""
    vinculo = entrar(client)
    pagina = texto_visivel(client.get(tela(vinculo)))
    assert "PDF" in pagina and "baix" in pagina
    assert "aparece no site para qualquer pessoa" in pagina


def test_cidade_passa_por_aprovacao(client):
    """Cidade do artesão (design: pública e com aprovação)."""
    from catalogo import pdf

    vinculo = entrar(client)
    cat = categoria_com_cor()
    artesao_no_site(cat, usuario=vinculo.usuario)
    pagina = f"/artesanato/{cat.slug}/"

    assert client.post(tela(vinculo), CAMPOS).status_code == 302
    assert perfil_de(vinculo).cidade == ""
    assert CIDADE not in texto_visivel(Client().get(pagina))
    assert CIDADE not in textos_de(pdf.dados(cat))
    assert f'value="{CIDADE}"' in client.get(tela(vinculo)).content.decode()
    fila = Client()
    fila.force_login(personagem("adm_artesaos"))
    assert CIDADE in texto_visivel(fila.get("/painel/aprovacoes/"))
    decidir_ultimo()

    assert perfil_de(vinculo).cidade == CIDADE
    assert CIDADE in texto_visivel(Client().get(pagina))
    assert CIDADE in textos_de(pdf.dados(cat))
    assert CIDADE not in str(itens_do_log())


@pytest.mark.parametrize(
    "valor, aceita", [("", True), ("c" * 80, True), ("c" * 81, False)]
)
def test_cidade_opcional_e_ate_80(client, valor, aceita):
    """Cidade do artesão (design: até 80, opcional)."""
    vinculo = entrar(client)
    perfil_de(vinculo, cidade=CIDADE)

    resposta = client.post(tela(vinculo), CAMPOS | {"cidade": valor})

    if aceita:
        assert resposta.status_code == 302
        decidir_ultimo()
        assert perfil_de(vinculo).cidade == valor
    else:
        assert resposta.status_code == 200
        assert 'aria-invalid="true"' in resposta.content.decode()
        assert not envios().exists()
