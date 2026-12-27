"""Só pela documentação: o formato ainda não foi visto com dados reais."""

from typing import Any

from suape.application.erros import RespostaInesperada
from suape.infrastructure.suap.sources.campos import obrigatorio


def caminho(chave: str) -> str:
    ano, periodo = chave.split(".")
    return f"/api/ensino/frequencia-periodo-letivo/{ano}/{periodo}/"


def normalizar(resposta: dict[str, Any]) -> dict[str, Any]:
    return {
        "faltas": _numero(resposta, "total_faltas"),
        "percentual": _numero(resposta, "percentual_frequencia"),
    }


def _numero(resposta: Any, campo: str) -> int | float:
    valor = obrigatorio(resposta, campo)
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise RespostaInesperada(f"campo {campo} não é número")
    return valor
