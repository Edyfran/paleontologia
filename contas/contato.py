"""Regras do contato público: telefone e endereços da web."""

import re
import unicodedata
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

LINKS_MAXIMOS = 5
LINK_MAXIMO = 300

validar_endereco = URLValidator(schemes=["http", "https"])

_TELEFONE = re.compile(r"\+?[0-9 ().-]+")
_NACIONAL = re.compile(r"([1-9][0-9])(9[0-9]{4}|[2-5][0-9]{3})([0-9]{4})")


def sem_invisiveis(texto):
    """Recusa o que muda a leitura sem aparecer, como inverter o texto."""
    if any(unicodedata.category(letra) in ("Cc", "Cf") for letra in texto):
        raise ValidationError("O texto tem caracteres invisíveis. Digite de novo.")


def validar_link(link):
    if not isinstance(link, str) or len(link) > LINK_MAXIMO:
        raise ValidationError(f"Cada link pode ter até {LINK_MAXIMO} caracteres.")
    try:
        validar_endereco(link)
    except ValidationError:
        raise ValidationError(
            "Use endereços completos, que comecem com http:// ou https://."
        ) from None
    sem_invisiveis(link)
    # `https://site.org@outro.org/` parece um site e abre outro.
    if "@" in urlsplit(link).netloc:
        raise ValidationError("Use o endereço sem usuário e senha.")


def validar_links(links):
    if not isinstance(links, list) or len(links) > LINKS_MAXIMOS:
        raise ValidationError(f"São no máximo {LINKS_MAXIMOS} links.")
    for link in links:
        validar_link(link)


def links_do_texto(texto):
    """Um por linha."""
    links = [linha.strip() for linha in texto.split("\n") if linha.strip()]
    validar_links(links)
    return links


def telefone_padrao(texto):
    """`(83) 99999-0000`, ou `ValidationError`."""
    digitos = re.sub(r"[^0-9]", "", texto)
    if texto.startswith("+") and not digitos.startswith("55"):
        digitos = ""  # De outro país.
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        digitos = digitos[2:]
    elif len(digitos) in (11, 12) and digitos.startswith("0"):
        digitos = digitos[1:]
    partes = _NACIONAL.fullmatch(digitos)
    if not (_TELEFONE.fullmatch(texto) and partes):
        raise ValidationError(
            "Escreva o telefone com DDD. Por exemplo: (83) 99999-0000."
        )
    return "({}) {}-{}".format(*partes.groups())


def ligacao(telefone):
    """O endereço `tel:` de um telefone já no padrão."""
    return "tel:+55" + re.sub(r"[^0-9]", "", telefone) if telefone else ""


def para_mostrar(links):
    """Pares (texto, é da web), venha o que vier. Só vira ligação o que é da web."""
    if not isinstance(links, list):
        return []
    return [(str(u), str(u).startswith(("http://", "https://"))) for u in links]
