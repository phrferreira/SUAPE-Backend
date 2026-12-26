"""Só pela documentação: o formato ainda não foi visto com dados reais."""

from typing import Any

from suape.infrastructure.suap.sources.campos import (
    booleano,
    identificador,
    lista,
    obrigatorio,
    texto,
)


def caminho(chave: str) -> str:
    return f"/api/ensino/diarios/{chave}/topicos/"


def normalizar(itens: list[Any]) -> dict[str, Any]:
    """O texto dos tópicos e das respostas não é guardado."""
    return {
        identificador(item): {
            "titulo": texto(obrigatorio(item, "titulo")),
            **_autor(item),
            "respostas": {identificador(r): _autor(r) for r in lista(item, "respostas")},
        }
        for item in itens
    }


def _autor(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "usuario": texto(obrigatorio(item, "usuario")),
        # Opcional na documentação, com falso como padrão
        "proprio": booleano(item, "proprio") if "proprio" in item else False,
    }
