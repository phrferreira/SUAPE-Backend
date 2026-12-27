from collections.abc import Mapping
from datetime import date
from typing import Any

from suape.domain.datas import dias_ate, ler_data


def lembrar(
    avaliacoes: Mapping[str, dict[str, Any]], hoje: date
) -> list[tuple[str, dict[str, Any]]]:
    """Na véspera. Se o resumo da véspera não saiu, a mesma chave ainda permite avisar no dia."""
    lembretes = []
    for id_, avaliacao in avaliacoes.items():
        dias = dias_ate(avaliacao.get("data"), hoje)
        if dias not in (0, 1):
            continue
        dados = {
            "nome": avaliacao["nome"],
            "data": avaliacao["data"],
            "diario": avaliacao["diario"],
            "dias": dias,
        }
        lembretes.append((f"avaliacao_chegando:{id_}:{ler_data(avaliacao['data'])}", dados))
    return lembretes
