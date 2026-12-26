from datetime import timedelta
from enum import StrEnum


class Fonte(StrEnum):
    """De onde vêm os dados no SUAP. Vários avisos podem usar a mesma fonte."""

    DIARIOS = "diarios"
    BOLETIM = "boletim"
    TRABALHOS = "trabalhos"
    MATERIAIS = "materiais"
    TOPICOS = "topicos"
    MENSAGENS = "mensagens"
    AVALIACOES = "avaliacoes"
    RESTAURANTE = "restaurante"
    JUSTIFICATIVAS = "justificativas"
    AUXILIO = "auxilio"

    @property
    def intervalo(self) -> timedelta:
        return _INTERVALOS.get(self, timedelta(minutes=30))


_INTERVALOS = {
    Fonte.DIARIOS: timedelta(days=1),
    Fonte.TOPICOS: timedelta(hours=3),
    Fonte.AVALIACOES: timedelta(hours=3),
    Fonte.JUSTIFICATIVAS: timedelta(hours=3),
    Fonte.AUXILIO: timedelta(hours=3),
}
