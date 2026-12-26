from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Any

from suape.domain.alerts import (
    auxilio_alimentacao,
    avaliacao,
    bloqueio_restaurante,
    falta_disciplina,
    falta_restaurante,
    justificativa,
    material,
    mensagem,
    nota,
    situacao,
    topico,
    trabalho,
)
from suape.domain.evento import Evento
from suape.domain.fonte import Fonte
from suape.domain.snapshot import Snapshot
from suape.domain.tipo_aviso import TipoAviso

Dados = dict[str, Any]


@dataclass(frozen=True)
class Aviso:
    tipo: TipoAviso
    fonte: Fonte
    comparar: Callable[[Dados, Dados], list[Dados]]
    chave_unica: Callable[[Dados, str], str]


AVISOS = (
    Aviso(TipoAviso.NOTA, Fonte.BOLETIM, nota.comparar, nota.chave_unica),
    Aviso(TipoAviso.SITUACAO, Fonte.BOLETIM, situacao.comparar, situacao.chave_unica),
    Aviso(
        TipoAviso.FALTA_DISCIPLINA,
        Fonte.BOLETIM,
        falta_disciplina.comparar,
        falta_disciplina.chave_unica,
    ),
    Aviso(TipoAviso.TRABALHO, Fonte.TRABALHOS, trabalho.comparar, trabalho.chave_unica),
    Aviso(TipoAviso.MATERIAL, Fonte.MATERIAIS, material.comparar, material.chave_unica),
    Aviso(TipoAviso.TOPICO, Fonte.TOPICOS, topico.comparar, topico.chave_unica),
    Aviso(TipoAviso.MENSAGEM, Fonte.MENSAGENS, mensagem.comparar, mensagem.chave_unica),
    Aviso(TipoAviso.AVALIACAO, Fonte.AVALIACOES, avaliacao.comparar, avaliacao.chave_unica),
    Aviso(
        TipoAviso.FALTA_RESTAURANTE,
        Fonte.RESTAURANTE,
        falta_restaurante.comparar,
        falta_restaurante.chave_unica,
    ),
    Aviso(
        TipoAviso.BLOQUEIO_RESTAURANTE,
        Fonte.RESTAURANTE,
        bloqueio_restaurante.comparar,
        bloqueio_restaurante.chave_unica,
    ),
    Aviso(
        TipoAviso.JUSTIFICATIVA,
        Fonte.JUSTIFICATIVAS,
        justificativa.comparar,
        justificativa.chave_unica,
    ),
    Aviso(
        TipoAviso.AUXILIO_ALIMENTACAO,
        Fonte.AUXILIO,
        auxilio_alimentacao.comparar,
        auxilio_alimentacao.chave_unica,
    ),
)
FONTES_DE_AVISOS = frozenset(aviso.fonte for aviso in AVISOS)


def fontes_dos_avisos(ligados: Collection[TipoAviso]) -> set[Fonte]:
    return {aviso.fonte for aviso in AVISOS if aviso.tipo in ligados}


def gerar_eventos(
    anterior: Snapshot | None, novo: Dados, ligados: Collection[TipoAviso], contexto: Dados
) -> list[Evento]:
    """Compara com a foto anterior. A primeira foto nunca gera aviso."""
    if anterior is None or anterior.dados is None or anterior.consultado_em is None:
        return []
    foto = anterior.consultado_em.isoformat()
    return [
        Evento(aviso.tipo.value, aviso.chave_unica(mudanca, foto), {**contexto, **mudanca})
        for aviso in AVISOS
        if aviso.fonte is anterior.fonte and aviso.tipo in ligados
        for mudanca in aviso.comparar(anterior.dados, novo)
    ]
