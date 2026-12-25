from typing import Any

from suape.infrastructure.suap.sources.campos import identificador, obrigatorio, texto


def caminho(chave: str) -> str:
    return f"/api/ensino/diarios/{chave}/trabalhos/"


def normalizar(itens: list[Any]) -> dict[str, Any]:
    return {
        identificador(item): {
            "titulo": texto(obrigatorio(item, "titulo")),
            "data_limite": texto(item.get("data_limite")),
            "url": texto(item.get("url")),
        }
        for item in itens
    }
