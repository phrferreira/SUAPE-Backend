from collections.abc import Mapping
from datetime import date
from typing import Any

from suape.domain.datas import dias_ate, ler_data

ANTECEDENCIA = 3
FIM_ETAPAS = tuple(f"fim_etapa_{etapa}" for etapa in range(1, 5))
INICIO_PROVA_FINAL = "inicio_prova_final"
INICIO_TRANCAMENTO = "inicio_trancamento"
FIM_TRANCAMENTO = "fim_trancamento"
MARCOS = (*FIM_ETAPAS, INICIO_PROVA_FINAL, INICIO_TRANCAMENTO, FIM_TRANCAMENTO)


def lembrar(calendario: Mapping[str, Any], hoje: date) -> list[tuple[str, dict[str, Any]]]:
    """Uma vez, 3 dias antes, ou no primeiro resumo depois disso se aquele não saiu."""
    lembretes = []
    for marco in MARCOS:
        dias = dias_ate(calendario.get(marco), hoje)
        if dias is None or not 0 <= dias <= ANTECEDENCIA:
            continue
        dados = {"marco": marco, "data": calendario[marco], "dias": dias}
        lembretes.append((f"calendario:{marco}:{ler_data(calendario[marco])}", dados))
    return lembretes
