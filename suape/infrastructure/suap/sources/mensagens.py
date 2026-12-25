from typing import Any

from suape.infrastructure.suap.sources.campos import identificador, obrigatorio, texto


def caminho(chave: str) -> str:
    return "/api/ensino/mensagens/entrada/nao-lidas/"


def normalizar(itens: list[Any]) -> dict[str, Any]:
    """O conteúdo da mensagem e os destinatários não são guardados."""
    return {
        identificador(item): {
            "assunto": texto(obrigatorio(item, "assunto")),
            "remetente": texto((item.get("remetente") or {}).get("nome")),
            "data_envio": texto(item.get("data_envio")),
        }
        for item in itens
    }
