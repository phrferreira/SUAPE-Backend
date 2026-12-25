from typing import Any


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    """Avisa qualquer troca de status: os textos possíveis não estão na documentação.

    Justificativa que acabou de aparecer não avisa, porque foi o próprio aluno que registrou.
    """
    return [
        {"id": id_, **justificativa, "antes": antigo[id_]["status"]}
        for id_, justificativa in novo.items()
        if id_ in antigo and justificativa["status"].casefold() != antigo[id_]["status"].casefold()
    ]


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"justificativa:{mudanca['id']}:{mudanca['status']}:{foto}"
