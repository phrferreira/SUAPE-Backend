from typing import Any


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "codigo_diario": codigo,
            "disciplina": disciplina["disciplina"],
            "antes": antigo[codigo]["faltas"] or 0,
            "faltas": disciplina["faltas"],
            "frequencia": disciplina["frequencia"],
        }
        for codigo, disciplina in novo.items()
        if codigo in antigo and (disciplina["faltas"] or 0) > (antigo[codigo]["faltas"] or 0)
    ]


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"falta_disciplina:{mudanca['codigo_diario']}:{mudanca['faltas']}:{foto}"
