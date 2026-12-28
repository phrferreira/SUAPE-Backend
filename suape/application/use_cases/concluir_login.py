from collections.abc import Callable
from datetime import datetime

from suape.application.erros import TermoNaoAceito
from suape.application.ports.aluno_repository_port import AlunoRepositoryPort, LoginSalvo
from suape.application.ports.suap_auth_port import SuapAuthPort
from suape.domain import termo


class ConcluirLogin:
    def __init__(
        self, suap: SuapAuthPort, alunos: AlunoRepositoryPort, agora: Callable[[], datetime]
    ) -> None:
        self._suap = suap
        self._alunos = alunos
        self._agora = agora

    async def executar(self, codigo: str, verificador: str, termo_versao: str | None) -> LoginSalvo:
        """`termo_versao` é a que o aluno acabou de aceitar no site, se aceitou.

        Sem o aceite da versão atual, agora ou num login anterior, nada é guardado.
        """
        tokens = await self._suap.trocar_codigo(codigo, verificador)
        dados = await self._suap.obter_dados(tokens.access_token)
        if termo_versao != termo.VERSAO:
            if await self._alunos.termo_aceito(dados.suap_user_id) != termo.VERSAO:
                raise TermoNaoAceito
        return await self._alunos.salvar_login(dados, tokens, termo.VERSAO, self._agora())
