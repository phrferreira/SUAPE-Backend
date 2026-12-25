from enum import StrEnum


class GrupoAviso(StrEnum):
    ENSINO = "ensino"
    RESTAURANTE_ASSISTENCIA = "restaurante_assistencia"
    LEMBRETES = "lembretes"


class TipoAviso(StrEnum):
    NOTA = "nota"
    SITUACAO = "situacao"
    FALTA_DISCIPLINA = "falta_disciplina"
    TRABALHO = "trabalho"
    MATERIAL = "material"
    TOPICO = "topico"
    MENSAGEM = "mensagem"
    AVALIACAO = "avaliacao"

    FALTA_RESTAURANTE = "falta_restaurante"
    BLOQUEIO_RESTAURANTE = "bloqueio_restaurante"
    JUSTIFICATIVA = "justificativa"
    AUXILIO_ALIMENTACAO = "auxilio_alimentacao"

    PRAZO_TRABALHO = "prazo_trabalho"
    AVALIACAO_CHEGANDO = "avaliacao_chegando"
    FREQUENCIA_BAIXA = "frequencia_baixa"
    DATAS_CALENDARIO = "datas_calendario"

    @property
    def grupo(self) -> GrupoAviso:
        return _GRUPOS.get(self, GrupoAviso.ENSINO)


_GRUPOS = {
    TipoAviso.FALTA_RESTAURANTE: GrupoAviso.RESTAURANTE_ASSISTENCIA,
    TipoAviso.BLOQUEIO_RESTAURANTE: GrupoAviso.RESTAURANTE_ASSISTENCIA,
    TipoAviso.JUSTIFICATIVA: GrupoAviso.RESTAURANTE_ASSISTENCIA,
    TipoAviso.AUXILIO_ALIMENTACAO: GrupoAviso.RESTAURANTE_ASSISTENCIA,
    TipoAviso.PRAZO_TRABALHO: GrupoAviso.LEMBRETES,
    TipoAviso.AVALIACAO_CHEGANDO: GrupoAviso.LEMBRETES,
    TipoAviso.FREQUENCIA_BAIXA: GrupoAviso.LEMBRETES,
    TipoAviso.DATAS_CALENDARIO: GrupoAviso.LEMBRETES,
}
