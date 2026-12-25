"""Leitura tolerante dos valores, e rígida com o que os avisos precisam."""

from decimal import Decimal, InvalidOperation
from typing import Any

from suape.application.erros import RespostaInesperada


def obrigatorio(item: Any, campo: str) -> Any:
    # A mensagem leva só o nome do campo: o conteúdo é dado pessoal
    if not isinstance(item, dict) or campo not in item:
        raise RespostaInesperada(f"falta o campo {campo}")
    return item[campo]


def identificador(item: Any, campo: str = "id") -> str:
    valor = obrigatorio(item, campo)
    if valor in (None, ""):
        raise RespostaInesperada(f"campo {campo} vazio")
    return str(valor)


def booleano(item: Any, campo: str) -> bool:
    valor = obrigatorio(item, campo)
    if not isinstance(valor, bool):
        raise RespostaInesperada(f"campo {campo} não é verdadeiro ou falso")
    return valor


def lista(item: Any, campo: str) -> list[Any]:
    valor = obrigatorio(item, campo)
    if not isinstance(valor, list):
        raise RespostaInesperada(f"campo {campo} não é uma lista")
    return valor


def texto(valor: Any) -> str | None:
    return " ".join(str(valor).split()) or None if valor is not None else None


def nota(valor: Any) -> str | None:
    """Deixa "8.50", "8,5" e 8.5 iguais, para o formato não virar aviso de nota alterada."""
    limpo = texto(valor)
    if limpo is None or limpo == "-":
        return None
    try:
        numero = Decimal(limpo.replace(",", "."))
    except InvalidOperation:
        return limpo
    if not numero.is_finite():
        return limpo
    return f"{numero.normalize():f}".replace(".", ",")
