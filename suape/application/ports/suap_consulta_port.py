from abc import ABC, abstractmethod
from typing import Any

from suape.domain.fonte import Fonte


class SuapConsultaPort(ABC):
    @abstractmethod
    async def consultar(self, fonte: Fonte, chave: str, access_token: str) -> dict[str, Any]:
        """Lê todas as páginas e devolve os dados já normalizados.

        Levanta TokenVencido, RotaNegada, RespostaInesperada ou SuapIndisponivel.
        """
