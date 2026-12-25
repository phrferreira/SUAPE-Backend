from typing import Any


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "codigo_diario": codigo,
            "disciplina": disciplina["disciplina"],
            "antes": antigo[codigo]["situacao"],
            "situacao": disciplina["situacao"],
        }
        for codigo, disciplina in novo.items()
        if codigo in antigo
        and disciplina["situacao"]
        and disciplina["situacao"] != antigo[codigo]["situacao"]
    ]


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"situacao:{mudanca['codigo_diario']}:{mudanca['situacao']}:{foto}"
