from typing import Any

from suape.infrastructure.suap.sources.campos import identificador, obrigatorio, texto


def caminho(chave: str) -> str:
    return f"/api/ensino/diarios/{chave}/materiais/"


def normalizar(itens: list[Any]) -> dict[str, Any]:
    return {
        identificador(item): {
            "descricao": texto(obrigatorio(item, "descricao")),
            "data": texto(item.get("data")),
            "url": texto(item.get("url")),
        }
        for item in itens
    }
