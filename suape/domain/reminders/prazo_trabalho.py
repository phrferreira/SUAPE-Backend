from collections.abc import Mapping
from datetime import date
from typing import Any

from suape.domain.datas import dias_ate, ler_data

MOMENTOS = {1: "vespera", 0: "dia"}


def lembrar(
    trabalhos: Mapping[str, dict[str, Any]], hoje: date
) -> list[tuple[str, dict[str, Any]]]:
    """Na véspera e no dia. A data vai na chave: um prazo adiado lembra de novo."""
    lembretes = []
    for id_, trabalho in trabalhos.items():
        dias = dias_ate(trabalho.get("data_limite"), hoje)
        if dias not in MOMENTOS or trabalho.get("expirado"):
            continue
        prazo = ler_data(trabalho["data_limite"])
        dados = {
            "titulo": trabalho["titulo"],
            "data": trabalho["data_limite"],
            "url": trabalho["url"],
            "dias": dias,
        }
        lembretes.append((f"prazo:{id_}:{prazo}:{MOMENTOS[dias]}", dados))
    return lembretes
