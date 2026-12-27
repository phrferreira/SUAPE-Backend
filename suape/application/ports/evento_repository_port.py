from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from suape.domain.evento import Evento
from suape.domain.tipo_aviso import TipoAviso


@dataclass(frozen=True)
class Lote:
    """Os eventos que vão juntos no mesmo e-mail."""

    id: str
    aluno_id: int
    nome: str
    email: str
    eventos: Sequence[Evento]


class EventoRepositoryPort(ABC):
    @abstractmethod
    async def preparar_lotes(self, inicio_do_dia: datetime) -> list[Lote]:
        """Junta o que está pendente: um lote de avisos e um de resumo por aluno.

        Um lembrete de antes de `inicio_do_dia` não sai mais: "amanhã" já seria mentira.

        Um lote que já existe e não foi enviado volta igual, para o reenvio não duplicar.
        """

    @abstractmethod
    async def marcar_enviado(self, lote_id: str, quando: datetime) -> None: ...

    @abstractmethod
    async def chaves_enviadas(self, aluno_id: int, tipo: TipoAviso) -> set[str]: ...

    @abstractmethod
    async def salvar_resumo(self, aluno_id: int, eventos: Sequence[Evento], agora: datetime) -> int:
        """Marca o resumo de hoje como feito e guarda os lembretes, numa só transação.

        Os que não saíram em dias anteriores são apagados: se ainda valem, estão em `eventos`.

        Devolve quantos são novos: zero se outra execução já fez o de hoje.
        """

    @abstractmethod
    async def apagar_anteriores_a(self, limite: datetime, limite_frequencia: datetime) -> None:
        """Os de frequência baixa têm limite próprio: a chave deles vale o período inteiro."""
