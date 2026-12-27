from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, time

from suape.application.ports.suap_auth_port import DadosSuap, TokensSuap
from suape.domain.aluno import Aluno, StatusAluno
from suape.domain.evento import Evento
from suape.domain.tipo_aviso import TipoAviso


@dataclass(frozen=True)
class Cadastro:
    aluno: Aluno
    preferencias: Mapping[TipoAviso, bool]


class AlunoRepositoryPort(ABC):
    @abstractmethod
    async def salvar_login(self, dados: DadosSuap, tokens: TokensSuap) -> int:
        """Cria ou atualiza o aluno, os tokens e as preferências numa só transação.

        Quem volta mantém o e-mail e as preferências que escolheu. Devolve o id do aluno.
        """

    @abstractmethod
    async def obter(self, aluno_id: int) -> Cadastro | None: ...

    @abstractmethod
    async def atualizar(
        self,
        aluno_id: int,
        *,
        email_aviso: str | None = None,
        hora_resumo: time | None = None,
        status: StatusAluno | None = None,
        preferencias: Mapping[TipoAviso, bool] | None = None,
    ) -> None:
        """Grava só o que foi informado."""

    @abstractmethod
    async def listar_ativos(self) -> list[int]: ...

    @abstractmethod
    async def listar_para_resumo(self, agora: datetime) -> list[int]:
        """Ativos com e-mail cuja hora do resumo já passou e que ainda não têm o de hoje.

        `agora` vem no fuso do aluno.
        """

    @abstractmethod
    async def obter_tokens(self, aluno_id: int) -> TokensSuap | None: ...

    @abstractmethod
    async def trocar_tokens(self, aluno_id: int, antigos: TokensSuap, novos: TokensSuap) -> None:
        """Grava a renovação, a não ser que um login já tenha trocado os `antigos`."""

    @abstractmethod
    async def pedir_novo_login(self, aluno_id: int, recusados: TokensSuap, evento: Evento) -> None:
        """Marca `precisa_login` e guarda o evento, se os tokens ainda são os `recusados`."""
