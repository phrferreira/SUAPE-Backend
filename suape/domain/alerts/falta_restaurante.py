from typing import Any


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    # Sem "faltas" ainda não houve uma foto de verdade
    if "faltas" not in antigo:
        return []
    return [
        {**falta, "strikes_restantes": novo["strikes_restantes"]}
        for id_, falta in novo.get("faltas", {}).items()
        if id_ not in antigo["faltas"]
    ]


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"falta_restaurante:{mudanca['data']}:{mudanca['refeicao']}"
