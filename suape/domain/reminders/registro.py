from collections.abc import Collection, Iterator
from datetime import date
from typing import Any

from suape.domain.evento import Entrega, Evento
from suape.domain.fonte import Fonte
from suape.domain.reminders import (
    avaliacao_chegando,
    datas_calendario,
    frequencia_baixa,
    prazo_trabalho,
)
from suape.domain.snapshot import CHAVE_UNICA_DA_FONTE, Fotos
from suape.domain.tipo_aviso import TipoAviso

# O worker só guarda a foto das fontes que algum aviso ou lembrete ligado usa
FONTES_POR_LEMBRETE = {
    TipoAviso.PRAZO_TRABALHO: {Fonte.TRABALHOS},
    TipoAviso.AVALIACAO_CHEGANDO: {Fonte.AVALIACOES},
    TipoAviso.FREQUENCIA_BAIXA: {Fonte.FREQUENCIA, Fonte.BOLETIM},
    TipoAviso.DATAS_CALENDARIO: {Fonte.CALENDARIO},
}
FONTES_DE_LEMBRETES = frozenset().union(*FONTES_POR_LEMBRETE.values())


def fontes_dos_lembretes(ligados: Collection[TipoAviso]) -> set[Fonte]:
    return set().union(*(f for tipo, f in FONTES_POR_LEMBRETE.items() if tipo in ligados))


def gerar_lembretes(
    fotos: Fotos,
    ligados: Collection[TipoAviso],
    hoje: date,
    limites_frequencia: Collection[int],
    ja_avisados: Collection[str],
) -> list[Evento]:
    """O que entra no resumo de hoje, só com o que já está guardado.

    `ja_avisados` são as chaves dos avisos de frequência baixa anteriores.
    """
    periodos = _dados(fotos, Fonte.DIARIOS, CHAVE_UNICA_DA_FONTE)
    periodo = periodos.get("periodo") or ""
    disciplinas = periodos.get("diarios", {})
    eventos = []

    def juntar(tipo: TipoAviso, lembretes: list[tuple[str, dict[str, Any]]], **contexto: Any):
        eventos.extend(
            Evento(tipo.value, chave, {**contexto, **dados}, Entrega.RESUMO)
            for chave, dados in lembretes
        )

    if TipoAviso.PRAZO_TRABALHO in ligados:
        for diario, trabalhos in _todas(fotos, Fonte.TRABALHOS):
            juntar(
                TipoAviso.PRAZO_TRABALHO,
                prazo_trabalho.lembrar(trabalhos, hoje),
                disciplina=disciplinas.get(diario),
            )
    if TipoAviso.AVALIACAO_CHEGANDO in ligados:
        avaliacoes = _dados(fotos, Fonte.AVALIACOES, CHAVE_UNICA_DA_FONTE)
        juntar(TipoAviso.AVALIACAO_CHEGANDO, avaliacao_chegando.lembrar(avaliacoes, hoje))
    if TipoAviso.FREQUENCIA_BAIXA in ligados:
        lembretes = frequencia_baixa.lembrar(
            periodo,
            _dados(fotos, Fonte.FREQUENCIA, periodo),
            _dados(fotos, Fonte.BOLETIM, periodo),
            limites_frequencia,
            ja_avisados,
        )
        juntar(TipoAviso.FREQUENCIA_BAIXA, lembretes)
    if TipoAviso.DATAS_CALENDARIO in ligados:
        calendario = _dados(fotos, Fonte.CALENDARIO, periodo)
        juntar(TipoAviso.DATAS_CALENDARIO, datas_calendario.lembrar(calendario, hoje))
    return eventos


def _dados(fotos: Fotos, fonte: Fonte, chave: str) -> dict[str, Any]:
    foto = fotos.get((fonte, chave))
    return (foto.dados if foto else None) or {}


def _todas(fotos: Fotos, fonte: Fonte) -> Iterator[tuple[str, dict[str, Any]]]:
    return ((chave, f.dados) for (origem, chave), f in fotos.items() if origem is fonte and f.dados)
