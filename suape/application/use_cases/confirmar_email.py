from collections.abc import Callable
from datetime import datetime

from suape.application.erros import LinkInvalido
from suape.application.ports.aluno_repository_port import AlunoRepositoryPort
from suape.application.ports.link_port import LinkPort


class ConfirmarEmail:
    """Passa a usar o e-mail pendente. O link vale uma vez e só para o último pedido."""

    def __init__(
        self, alunos: AlunoRepositoryPort, links: LinkPort, agora: Callable[[], datetime]
    ) -> None:
        self._alunos = alunos
        self._links = links
        self._agora = agora

    async def verificar(self, token: str) -> None:
        """Levanta LinkInvalido, sem mudar nada."""
        await self._ler(token)

    async def executar(self, token: str) -> None:
        aluno_id, email = await self._ler(token)
        if not await self._alunos.confirmar_email(aluno_id, email):
            raise LinkInvalido

    async def _ler(self, token: str) -> tuple[int, str]:
        aluno_id = self._links.ler_confirmacao(token, self._agora())
        cadastro = await self._alunos.obter(aluno_id)
        pendente = cadastro.aluno.email_pendente if cadastro else None
        if pendente is None or not self._links.confirma(token, pendente):
            raise LinkInvalido
        return aluno_id, pendente
