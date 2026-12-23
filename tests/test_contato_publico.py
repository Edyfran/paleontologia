"""Contato no perfil: mudanças add-catalogo-artesaos e add-turismo.

Requisitos "Contato público do artesão" e "Contato do guia".
"""

import re

import pytest
from conftest import (
    criar_local,
    criar_roteiro,
    enviar_perfil,
    itens_do_log,
    novo_guia,
    perfil_de,
    personagem,
    texto_visivel,
    vinculo_de,
)
from django.core.exceptions import ValidationError
from django.test import Client

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("senhas_rapidas")]

FILA = "/painel/aprovacoes/"
TELEFONE = "(83) 99999-0000"
ENDERECO = "Rua de Exemplo, 10, Sousa"
REDES = ["https://exemplo.org/perfil", "http://exemplo.net/x"]
CAMPOS = {
    "nome_publico": "Nome de exemplo",
    "apresentacao": "",
    "telefone": TELEFONE,
    "endereco": ENDERECO,
    "redes": "\r\n".join(REDES),
}


def envios():
    from aprovacao.models import Envio

    return Envio.objects


def tela(vinculo):
    return f"/painel/perfil/{vinculo.pk}/"


@pytest.fixture
def artesao(client):
    usuario = personagem("artesao")
    client.force_login(usuario)
    return vinculo_de(usuario, "artesaos")


@pytest.fixture
def guia(client):
    usuario, vinculo = novo_guia()
    client.force_login(usuario)
    return vinculo


def decidir_ultimo(acao="aprovar", quem="portal"):
    from aprovacao import servicos

    getattr(servicos, acao)(envios().last(), personagem(quem))


def contato_de(vinculo):
    perfil = perfil_de(vinculo)
    return perfil.telefone, perfil.endereco, perfil.redes


def test_contato_enviado_e_aprovado(client, artesao):
    """Contato público do artesão, "Contato enviado"."""
    assert client.post(tela(artesao), CAMPOS).status_code == 302
    assert contato_de(artesao) == ("", "", [])
    fila = Client()
    fila.force_login(personagem("adm_artesaos"))
    pagina = fila.get(FILA)
    for trecho in (TELEFONE, ENDERECO, *REDES):
        assert trecho in texto_visivel(pagina)
    decidir_ultimo()
    assert contato_de(artesao) == (TELEFONE, ENDERECO, REDES)
    pagina = texto_visivel(client.get(tela(artesao)))
    assert TELEFONE in pagina and ENDERECO in pagina and REDES[0] in pagina
    # O registro guarda o nome dos campos, nunca o contato.
    assert TELEFONE not in str(itens_do_log()) and ENDERECO not in str(itens_do_log())
    assert "telefone" in itens_do_log()[0][2]


def publico(vinculo):
    return perfil_de(vinculo).endereco_publico


def test_endereco_so_e_publico_com_a_opcao(client, artesao):
    """Contato público do artesão, "Endereço sem a opção ligada"."""
    pagina = client.get(tela(artesao)).content.decode()
    opcao = re.search(r'<input[^>]*name="publicar_endereco"[^>]*>', pagina)[0]
    assert "checked" not in opcao
    client.post(tela(artesao), CAMPOS)
    assert envios().get().dados["publicar_endereco"] is False
    decidir_ultimo()
    assert contato_de(artesao)[1] == ENDERECO and publico(artesao) == ""
    assert "não aparece no site" in texto_visivel(client.get(tela(artesao)))

    client.post(tela(artesao), CAMPOS | {"publicar_endereco": "on"})
    assert publico(artesao) == "", "ligar espera a aprovação"
    decidir_ultimo()
    assert publico(artesao) == ENDERECO


def test_desligar_a_opcao_vale_na_hora(client, artesao):
    """Contato público do artesão, "Desligar a opção"."""
    perfil_de(artesao, nome_publico="Antes", endereco=ENDERECO, publicar_endereco=True)
    client.post(tela(artesao), CAMPOS)
    assert publico(artesao) == ""
    assert perfil_de(artesao).nome_publico == "Antes", "o resto espera a aprovação"
    registros = itens_do_log()
    assert {r[0] for r in registros} == {"alterou", "enviou"}
    assert ENDERECO not in str(registros)
    decidir_ultimo("recusar")
    assert publico(artesao) == "", "a recusa não publica de novo"


def test_opcao_sem_endereco(client, artesao):
    """Contato público do artesão (design: ligada sem endereço, volta com erro)."""
    dados = CAMPOS | {"endereco": "", "publicar_endereco": "on"}
    resposta = client.post(tela(artesao), dados)
    assert resposta.status_code == 200 and not envios().exists()
    with pytest.raises(ValidationError):
        enviar_perfil(artesao.usuario, dados={"publicar_endereco": True})


def test_fila_mostra_se_o_endereco_vai_ser_publico(client, artesao):
    """Contato público do artesão: quem aprova vê a opção."""
    client.post(tela(artesao), CAMPOS | {"publicar_endereco": "on"})
    fila = Client()
    fila.force_login(personagem("adm_artesaos"))
    pagina = texto_visivel(fila.get(FILA))
    assert re.search(r"Publicar endereço\s+Agora\s+Não\s+Proposto\s+Sim", pagina)


def test_formulario_volta_com_o_contato(client, artesao):
    """Contato público do artesão: o formulário abre com o pendente ou o aprovado."""
    client.post(tela(artesao), CAMPOS)
    for _ in range(2):
        pagina = client.get(tela(artesao)).content.decode()
        assert f'value="{TELEFONE}"' in pagina
        assert "\n".join(REDES) in pagina
        if envios().filter(situacao="pendente").exists():
            decidir_ultimo()


def test_aviso_no_formulario(client, artesao):
    """Contato público do artesão, "Aviso no formulário"."""
    pagina = texto_visivel(client.get(tela(artesao)))
    assert "aparece no site para qualquer pessoa" in pagina


def test_contato_em_branco(client, artesao):
    """Contato público do artesão, "Sem contato"."""
    dados = CAMPOS | {"telefone": "", "endereco": "", "redes": ""}
    assert client.post(tela(artesao), dados).status_code == 302
    decidir_ultimo()
    assert contato_de(artesao) == ("", "", [])


@pytest.mark.parametrize(
    "digitado, gravado",
    [
        ("83999990000", TELEFONE),
        ("+55 83 99999-0000", TELEFONE),
        ("55 (83) 99999.0000", TELEFONE),
        ("083 99999-0000", TELEFONE),
        ("(83) 3333-0000", "(83) 3333-0000"),
        # DDD 55 não é confundido com o código do país.
        ("(55) 99999-0000", "(55) 99999-0000"),
    ],
)
def test_telefone_aceito(client, artesao, digitado, gravado):
    """Contato público do artesão (design: formatos do telefone)."""
    client.post(tela(artesao), CAMPOS | {"telefone": digitado})
    assert envios().get().dados["telefone"] == gravado


@pytest.mark.parametrize(
    "campos",
    [
        {"telefone": "99999-0000"},
        {"telefone": "839999900001"},
        {"telefone": "ligue 83999990000"},
        {"telefone": "+1 212 555 0100"},
        {"telefone": "(00) 99999-0000"},
        {"telefone": "٨٣٩٩٩٩٩٠٠٠٠"},
        {"endereco": "x" * 201},
        {"redes": "@exemplo"},
        {"redes": "javascript:alert(1)"},
        {"redes": "\n".join(f"{REDES[0]}/{n}" for n in range(6))},
        {"redes": REDES[0] + "a" * 300},
        {"redes": "https://exemplo.org@exemplo.net/"},
        {"redes": "https://exemplo.org/\u202egpj.exe"},
        {"redes": "https://exemplo.org/\x01"},
        {"endereco": "Rua \u202eolpmexE"},
    ],
)
def test_contato_recusado(client, artesao, campos):
    """Contato público do artesão (design: limites de cada campo)."""
    resposta = client.post(tela(artesao), CAMPOS | campos)
    assert resposta.status_code == 200
    assert 'aria-invalid="true"' in resposta.content.decode()
    assert not envios().exists()


@pytest.mark.parametrize(
    "dados",
    [
        {"redes": ["javascript:alert(1)"]},
        {"redes": "https://exemplo.org"},
        {"redes": [1]},
        {"redes": [REDES[0]] * 6},
        {"telefone": "83999990000"},
        {"telefone": 83},
        {"endereco": ["x"]},
        {"endereco": "x", "publicar_endereco": "sim"},
    ],
)
def test_servico_confere_o_contato(artesao, dados):
    """Contato público do artesão: o envio é conferido também fora do formulário."""
    with pytest.raises(ValidationError):
        enviar_perfil(artesao.usuario, dados={"nome_publico": "x"} | dados)


@pytest.mark.parametrize("acao", ["aprovar", "recusar"])
def test_envio_decidido_nao_guarda_o_contato(client, artesao, acao):
    """Contato público do artesão (design: contato antigo não fica guardado)."""
    client.post(tela(artesao), CAMPOS)
    decidir_ultimo(acao)
    primeiro = envios().get()
    assert primeiro.dados == {} and primeiro.decidido_por
    client.post(tela(artesao), CAMPOS)
    assert envios().last().dados["telefone"] == TELEFONE


def test_papel_retirado_nao_deixa_o_contato(client, artesao):
    """Contato público do artesão (design: contato antigo não fica guardado)."""
    client.post(tela(artesao), CAMPOS)
    adm = Client()
    adm.force_login(personagem("adm_artesaos"))
    adm.post(f"/painel/vinculos/{artesao.pk}/remover/")
    envio = envios().get()
    assert (envio.situacao, envio.dados) == ("recusado", {})


def test_guia_nao_tem_endereco(client, guia):
    """Contato do guia (design: o endereço é só do artesão)."""
    assert 'name="endereco"' not in client.get(tela(guia)).content.decode()
    client.post(tela(guia), CAMPOS)
    assert not {"endereco", "publicar_endereco"} & set(envios().get().dados)
    with pytest.raises(ValidationError):
        enviar_perfil(guia.usuario, "turismo", {"endereco": ENDERECO})
    fila = Client()
    fila.force_login(personagem("adm_turismo"))
    pagina = texto_visivel(fila.get(FILA))
    assert TELEFONE in pagina and "Endereço" not in pagina


def test_envio_antigo_continua_valendo(artesao):
    """Contato público (design: pendente de antes da mudança não mexe nele)."""
    perfil_de(artesao, telefone=TELEFONE, redes=REDES)
    enviar_perfil(artesao.usuario)
    decidir_ultimo()
    assert contato_de(artesao) == (TELEFONE, "", REDES)
    assert perfil_de(artesao).nome_publico == "Nome proposto"


@pytest.fixture
def roteiro_com_contato():
    vinculo = novo_guia("Maria Guia")[1]
    perfil_de(vinculo, telefone=TELEFONE, redes=REDES, endereco=ENDERECO)
    return criar_roteiro(vinculo, [criar_local("Vale"), criar_local("Praça")])


@pytest.mark.parametrize("onde", ["/turismo/guias/", "/turismo/roteiros/{}/"])
def test_visitante_fala_com_o_guia(roteiro_com_contato, onde):
    """Contato do guia, "Falar com o guia"."""
    resposta = Client().get(onde.format(roteiro_com_contato.slug))
    pagina = resposta.content.decode()
    assert TELEFONE in texto_visivel(resposta)
    assert 'href="tel:+5583999990000"' in pagina
    for rede in REDES:
        assert f'href="{rede}"' in pagina
    assert 'rel="noopener noreferrer nofollow"' in pagina
    assert ENDERECO not in pagina


def test_contato_pendente_nao_aparece(client, guia):
    """Contato do guia: só depois de aprovado."""
    perfil_de(guia, nome_publico="Maria Guia")
    client.post(tela(guia), CAMPOS)
    assert TELEFONE not in Client().get("/turismo/guias/").content.decode()
    decidir_ultimo("recusar")
    assert TELEFONE not in Client().get("/turismo/guias/").content.decode()


def test_guia_sem_contato():
    """Contato do guia, "Guia sem contato": só o nome."""
    novo_guia("Maria Guia")
    pagina = Client().get("/turismo/guias/").content.decode()
    assert "Maria Guia" in pagina
    assert "tel:" not in pagina and "Telefone" not in pagina and "Redes" not in pagina
