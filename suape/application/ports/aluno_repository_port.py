from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import time

from suape.application.ports.suap_auth_port import DadosSuap, TokensSuap
from suape.domain.aluno import Aluno, StatusAluno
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
