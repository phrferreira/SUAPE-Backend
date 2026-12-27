from abc import ABC, abstractmethod
from datetime import datetime


class LinkPort(ABC):
    """Links assinados que vão por e-mail e valem sem login."""

    @abstractmethod
    def descadastro(self, aluno_id: int) -> str:
        """Sempre o mesmo para o aluno, sem prazo: um e-mail antigo ainda precisa descadastrar."""

    @abstractmethod
    def confirmacao(self, aluno_id: int, email: str, expira_em: datetime) -> str: ...

    @abstractmethod
    def ler_descadastro(self, token: str) -> int:
        """Devolve o id do aluno. Levanta LinkInvalido."""

    @abstractmethod
    def ler_confirmacao(self, token: str, agora: datetime) -> int:
        """Devolve o id do aluno. Levanta LinkInvalido, também quando o prazo passou."""

    @abstractmethod
    def confirma(self, token: str, email: str) -> bool:
        """Diz se o link foi enviado a este e-mail."""
