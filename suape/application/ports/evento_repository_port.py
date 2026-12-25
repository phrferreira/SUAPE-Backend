from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from suape.domain.evento import Evento


@dataclass(frozen=True)
class Lote:
    """Os eventos que vão juntos no mesmo e-mail."""

    id: str
    nome: str
    email: str
    eventos: Sequence[Evento]


class EventoRepositoryPort(ABC):
    @abstractmethod
    async def preparar_lotes(self) -> list[Lote]:
        """Junta os avisos imediatos pendentes, um lote por aluno.

        Um lote que já existe e não foi enviado volta igual, para o reenvio não duplicar.
        """

    @abstractmethod
    async def marcar_enviado(self, lote_id: str, quando: datetime) -> None: ...

    @abstractmethod
    async def apagar_anteriores_a(self, limite: datetime) -> None: ...
