from collections.abc import Mapping
from datetime import time

from suape.application.erros import AlunoNaoEncontrado, PrecisaEntrarDeNovo
from suape.application.ports.aluno_repository_port import AlunoRepositoryPort, Cadastro
from suape.domain.aluno import StatusAluno
from suape.domain.tipo_aviso import TipoAviso


class AtualizarCadastro:
    def __init__(self, alunos: AlunoRepositoryPort) -> None:
        self._alunos = alunos

    async def executar(
        self,
        aluno_id: int,
        *,
        email_aviso: str | None = None,
        hora_resumo: time | None = None,
        pausado: bool | None = None,
        preferencias: Mapping[TipoAviso, bool] | None = None,
    ) -> Cadastro:
        atual = await self._obter(aluno_id)
        status = None
        if pausado is not None:
            if atual.aluno.status is StatusAluno.PRECISA_LOGIN:
                raise PrecisaEntrarDeNovo
            status = StatusAluno.PAUSADO if pausado else StatusAluno.ATIVO
        await self._alunos.atualizar(
            aluno_id,
            email_aviso=email_aviso,
            hora_resumo=hora_resumo,
            status=status,
            preferencias=preferencias,
        )
        return await self._obter(aluno_id)

    async def _obter(self, aluno_id: int) -> Cadastro:
        cadastro = await self._alunos.obter(aluno_id)
        if cadastro is None:
            raise AlunoNaoEncontrado
        return cadastro
