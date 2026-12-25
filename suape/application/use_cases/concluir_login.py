from suape.application.ports.aluno_repository_port import AlunoRepositoryPort
from suape.application.ports.suap_auth_port import SuapAuthPort


class ConcluirLogin:
    def __init__(self, suap: SuapAuthPort, alunos: AlunoRepositoryPort) -> None:
        self._suap = suap
        self._alunos = alunos

    async def executar(self, codigo: str, verificador: str) -> int:
        tokens = await self._suap.trocar_codigo(codigo, verificador)
        dados = await self._suap.obter_dados(tokens.access_token)
        return await self._alunos.salvar_login(dados, tokens)
