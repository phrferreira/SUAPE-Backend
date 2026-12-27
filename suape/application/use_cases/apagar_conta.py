import logging

from suape.application.ports.aluno_repository_port import AlunoRepositoryPort
from suape.application.ports.link_port import LinkPort

log = logging.getLogger(__name__)


class ApagarConta:
    """Apaga o aluno e tudo que é dele. Repetir não é erro."""

    def __init__(self, alunos: AlunoRepositoryPort, links: LinkPort) -> None:
        self._alunos = alunos
        self._links = links

    async def executar(self, aluno_id: int) -> None:
        await self._alunos.apagar(aluno_id)
        log.info("Conta do aluno %s apagada", aluno_id)

    def verificar_link(self, token: str) -> None:
        """Levanta LinkInvalido, sem apagar nada."""
        self._links.ler_descadastro(token)

    async def executar_por_link(self, token: str) -> None:
        await self.executar(self._links.ler_descadastro(token))
