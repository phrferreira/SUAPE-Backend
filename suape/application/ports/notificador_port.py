from abc import ABC, abstractmethod

from suape.application.ports.evento_repository_port import Lote


class NotificadorPort(ABC):
    @abstractmethod
    async def enviar(self, lote: Lote) -> None:
        """Repetir o mesmo lote não manda outra mensagem. Levanta FalhaNoEnvio."""

    @abstractmethod
    async def enviar_confirmacao(self, email: str, link: str) -> None:
        """Levanta FalhaNoEnvio."""
