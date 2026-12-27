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


Fotos = dict[tuple[Fonte, str], Snapshot]


def juntar(fonte: Fonte, antigo: dict[str, Any], novo: dict[str, Any]) -> dict[str, Any]:
    """O que guardar depois de comparar.

    Uma resposta incompleta do SUAP não pode apagar o que já se sabia: quando o item voltasse,
    viraria aviso de novo. Nas listas basta o id; no resto fica o último valor conhecido.
    """
    if fonte is Fonte.BOLETIM:
        juntos = {codigo: _juntar_disciplina(antigo.get(codigo), d) for codigo, d in novo.items()}
        return {**antigo, **juntos}
    if fonte is Fonte.JUSTIFICATIVAS:
        return {**antigo, **novo}
    if fonte is Fonte.TOPICOS:
        return {**antigo, **{id_: _juntar_topico(antigo.get(id_), t) for id_, t in novo.items()}}
    if fonte is Fonte.RESTAURANTE:
        faltas = {**antigo.get("faltas", {}), **novo.get("faltas", {})}
        return {**antigo, **novo, "faltas": faltas} if novo else antigo
    if fonte in (Fonte.FREQUENCIA, Fonte.CALENDARIO):
        return novo or antigo
    if fonte is Fonte.AUXILIO:
        return _juntar_auxilio(antigo, novo) if antigo and novo else novo or antigo
    return {**{id_: {} for id_ in antigo}, **novo}


def _juntar_topico(antigo: dict[str, Any] | None, novo: dict[str, Any]) -> dict[str, Any]:
    if antigo is None:
        return novo
    return {**novo, "respostas": {**antigo["respostas"], **novo["respostas"]}}


def _juntar_auxilio(antigo: dict[str, Any], novo: dict[str, Any]) -> dict[str, Any]:
    return {
        **novo,
        "participacoes": {**antigo["participacoes"], **novo["participacoes"]},
        "refeicoes": novo["refeicoes"] or antigo["refeicoes"],
    }


def _juntar_disciplina(antiga: dict[str, Any] | None, nova: dict[str, Any]) -> dict[str, Any]:
    if antiga is None:
        return nova
    notas = {
        etapa: antiga["notas"].get(etapa) if nota is None else nota
        for etapa, nota in nova["notas"].items()
    }
    conhecidos = {campo: valor for campo, valor in nova.items() if valor is not None}
    return {**antiga, **conhecidos, "notas": {**antiga["notas"], **notas}}
