from collections.abc import Callable
from datetime import datetime, timedelta

from suape.application.erros import AlunoNaoEncontrado, EnvioNaoConfigurado, FalhaNoEnvio
from suape.application.ports.aluno_repository_port import AlunoRepositoryPort, Cadastro
from suape.application.ports.link_port import LinkPort
from suape.application.ports.notificador_port import NotificadorPort

VALIDADE = timedelta(hours=24)
# Quem recebe pode não ser o aluno: sem a espera, o SUAPE serviria para encher a caixa de alguém
ESPERA = timedelta(minutes=5)


class PedirTrocaDeEmail:
    """Manda um link ao endereço novo. O atual continua valendo até a confirmação."""

    def __init__(
        self,
        alunos: AlunoRepositoryPort,
        links: LinkPort,
        notificador: NotificadorPort | None,
        agora: Callable[[], datetime],
    ) -> None:
        self._alunos = alunos
        self._links = links
        self._notificador = notificador
        self._agora = agora

    async def executar(self, aluno_id: int, email: str) -> Cadastro:
        if self._notificador is None:
            raise EnvioNaoConfigurado
        agora = self._agora()
        await self._alunos.guardar_email_pendente(aluno_id, email, agora, agora - ESPERA)
        try:
            await self._notificador.enviar_confirmacao(
                email, self._links.confirmacao(aluno_id, email, agora + VALIDADE)
            )
        except FalhaNoEnvio:
            # Sem isto, o aluno teria que esperar para tentar de novo
            await self._alunos.descartar_email_pendente(aluno_id, email)
            raise
        cadastro = await self._alunos.obter(aluno_id)
        if cadastro is None:
            raise AlunoNaoEncontrado
        return cadastro
