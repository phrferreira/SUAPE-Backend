from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ResumoCiclo:
    iniciado_em: datetime
    alunos: int = 0
    consultas: int = 0
    falhas: int = 0
    eventos: int = 0


class CicloRepositoryPort(ABC):
    @abstractmethod
    async def registrar(self, resumo: ResumoCiclo, terminado_em: datetime) -> None: ...

    @abstractmethod
    async def ultimo_termino(self) -> datetime | None: ...

    @abstractmethod
    async def apagar_anteriores_a(self, limite: datetime) -> None: ...
