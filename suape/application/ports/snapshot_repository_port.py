from abc import ABC, abstractmethod
from collections.abc import Collection, Sequence
from datetime import datetime

from suape.domain.evento import Evento
from suape.domain.fonte import Fonte
from suape.domain.snapshot import Snapshot

Fotos = dict[tuple[Fonte, str], Snapshot]


class SnapshotRepositoryPort(ABC):
    @abstractmethod
    async def obter(self, aluno_id: int) -> Fotos: ...

    @abstractmethod
    async def salvar(
        self, aluno_id: int, anterior: Snapshot | None, novo: Snapshot, eventos: Sequence[Evento]
    ) -> bool:
        """Grava a foto e os eventos dela numa só transação.

        Devolve False, sem gravar nada, se outra execução já trocou a foto `anterior`.
        """

    @abstractmethod
    async def adiar(self, aluno_id: int, fonte: Fonte, chave: str, ate: datetime) -> None:
        """Muda só a hora da próxima consulta."""

    @abstractmethod
    async def apagar(self, aluno_id: int, fontes: Collection[Fonte]) -> None: ...
