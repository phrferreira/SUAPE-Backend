from dataclasses import dataclass
from datetime import datetime
from typing import Any

from suape.domain.fonte import Fonte

CHAVE_UNICA_DA_FONTE = "atual"


@dataclass(frozen=True)
class Snapshot:
    """Última foto de uma fonte. `chave` é o período, o id do diário ou "atual"."""

    fonte: Fonte
    chave: str
    # Vazio enquanto nenhuma consulta deu certo
    dados: dict[str, Any] | None
    consultado_em: datetime | None
    proxima_consulta: datetime


def juntar(fonte: Fonte, antigo: dict[str, Any], novo: dict[str, Any]) -> dict[str, Any]:
    """O que guardar depois de comparar.

    Uma resposta incompleta do SUAP não pode apagar o que já se sabia: quando o item voltasse,
    viraria aviso de novo. No boletim fica o último valor conhecido; nas listas, só o id.
    """
    if fonte is Fonte.BOLETIM:
        juntos = {codigo: _juntar_disciplina(antigo.get(codigo), d) for codigo, d in novo.items()}
        return {**antigo, **juntos}
    return {**{id_: {} for id_ in antigo}, **novo}


def _juntar_disciplina(antiga: dict[str, Any] | None, nova: dict[str, Any]) -> dict[str, Any]:
    if antiga is None:
        return nova
    notas = {
        etapa: antiga["notas"].get(etapa) if nota is None else nota
        for etapa, nota in nova["notas"].items()
    }
    conhecidos = {campo: valor for campo, valor in nova.items() if valor is not None}
    return {**antiga, **conhecidos, "notas": {**antiga["notas"], **notas}}
