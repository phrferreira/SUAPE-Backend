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


@dataclass(frozen=True)
class LoginSalvo:
    aluno_id: int
    conta_nova: bool


class AlunoRepositoryPort(ABC):
    @abstractmethod
    async def termo_aceito(self, suap_user_id: str) -> str | None:
        """Versão do termo que o aluno aceitou, se ele já tem conta."""

    @abstractmethod
    async def salvar_login(
        self, dados: DadosSuap, tokens: TokensSuap, termo_versao: str, agora: datetime
    ) -> LoginSalvo:
        """Cria ou atualiza o aluno, os tokens e as preferências numa só transação.

        Quem volta mantém o e-mail e as preferências que escolheu, e a data do aceite se o
        termo é o mesmo.
        """

    @abstractmethod
    async def obter(self, aluno_id: int) -> Cadastro | None: ...

    @abstractmethod
    async def atualizar(
        self,
        aluno_id: int,
        *,
        hora_resumo: time | None = None,
        status: StatusAluno | None = None,
        preferencias: Mapping[TipoAviso, bool] | None = None,
    ) -> None:
        """Grava só o que foi informado."""

    @abstractmethod
    async def guardar_email_pendente(
        self, aluno_id: int, email: str, agora: datetime, limite: datetime
    ) -> None:
        """Levanta PedidoRecente se o último pedido foi depois de `limite`.

        Levanta AlunoNaoEncontrado se a conta não existe mais.
        """

    @abstractmethod
    async def descartar_email_pendente(self, aluno_id: int, email: str) -> None:
        """Desfaz o pedido, se ele ainda é o deste e-mail."""

    @abstractmethod
    async def confirmar_email(self, aluno_id: int, email: str) -> bool:
        """Passa a usar o e-mail pendente. Devolve False se ele já não é este."""

    @abstractmethod
    async def apagar(self, aluno_id: int) -> None:
        """Apaga o aluno, os tokens, as preferências, as fotos e os eventos."""

    @abstractmethod
    async def listar_ativos(self) -> list[int]:
        """Só quem aceitou o termo: sem o aceite, o SUAPE não consulta nada."""

    @abstractmethod
    async def listar_para_resumo(self, agora: datetime) -> list[int]:
        """Ativos com termo aceito e e-mail, já na hora do resumo e ainda sem o de hoje.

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
