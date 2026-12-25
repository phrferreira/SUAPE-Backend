from datetime import timedelta
from enum import StrEnum


class Fonte(StrEnum):
    """De onde vêm os dados no SUAP. Vários avisos podem usar a mesma fonte."""

    DIARIOS = "diarios"
    BOLETIM = "boletim"
    TRABALHOS = "trabalhos"
    MATERIAIS = "materiais"
    MENSAGENS = "mensagens"

    @property
    def intervalo(self) -> timedelta:
        return timedelta(days=1) if self is Fonte.DIARIOS else timedelta(minutes=30)
