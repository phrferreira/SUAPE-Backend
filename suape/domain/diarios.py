"""Período letivo acompanhado e os diários do aluno nele.

Formato: {"periodo": "2026.1", "diarios": {id: disciplina}, "anterior": ..., "trocou_em": ...}
"""

from datetime import datetime, timedelta
from typing import Any

# Notas finais e situação ainda saem depois que o período seguinte já tem diários
ACOMPANHAR_ANTERIOR = timedelta(days=60)


def atualizar_diarios(
    antigo: dict[str, Any] | None, novo: dict[str, Any], agora: datetime
) -> dict[str, Any]:
    if antigo is None or antigo["periodo"] is None:
        return {**novo, "anterior": None, "trocou_em": None}
    # Lista vazia ou período que recua é falha do SUAP, não mudança
    if novo["periodo"] is None or novo["periodo"] < antigo["periodo"]:
        return antigo
    if novo["periodo"] == antigo["periodo"]:
        return {**antigo, **novo}
    return {**novo, "anterior": antigo["periodo"], "trocou_em": agora.isoformat()}


def periodos_do_boletim(dados: dict[str, Any], agora: datetime) -> list[str]:
    periodos = [dados["periodo"]] if dados["periodo"] else []
    if dados.get("anterior"):
        if agora - datetime.fromisoformat(dados["trocou_em"]) < ACOMPANHAR_ANTERIOR:
            periodos.append(dados["anterior"])
    return periodos
