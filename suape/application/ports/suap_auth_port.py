from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class TokensSuap:
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expira_em: datetime


@dataclass(frozen=True)
class DadosSuap:
    suap_user_id: str
    nome: str
    email: str | None


class SuapAuthPort(ABC):
    @abstractmethod
    def url_autorizacao(self, estado: str, desafio: str) -> str: ...

    @abstractmethod
    async def trocar_codigo(self, codigo: str, verificador: str) -> TokensSuap: ...

    @abstractmethod
    async def renovar(self, refresh_token: str) -> TokensSuap:
        """Levanta LoginRecusado só quando o aluno precisa mesmo entrar de novo."""

    @abstractmethod
    async def obter_dados(self, access_token: str) -> DadosSuap: ...
