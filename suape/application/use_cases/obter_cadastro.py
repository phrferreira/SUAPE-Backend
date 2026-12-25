from suape.application.erros import AlunoNaoEncontrado
from suape.application.ports.aluno_repository_port import AlunoRepositoryPort, Cadastro


class ObterCadastro:
    def __init__(self, alunos: AlunoRepositoryPort) -> None:
        self._alunos = alunos

    async def executar(self, aluno_id: int) -> Cadastro:
        cadastro = await self._alunos.obter(aluno_id)
        if cadastro is None:
            raise AlunoNaoEncontrado
        return cadastro
