from typing import Any


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    mudancas = []
    for codigo, disciplina in novo.items():
        # Disciplina que acabou de entrar no boletim: é a primeira foto dela
        if codigo not in antigo:
            continue
        for etapa, nota in disciplina["notas"].items():
            antes = antigo[codigo]["notas"].get(etapa)
            if nota is not None and nota != antes:
                mudancas.append(
                    {
                        "codigo_diario": codigo,
                        "disciplina": disciplina["disciplina"],
                        "etapa": etapa,
                        "antes": antes,
                        "nota": nota,
                    }
                )
    return mudancas


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"nota:{mudanca['codigo_diario']}:{mudanca['etapa']}:{mudanca['nota']}:{foto}"
