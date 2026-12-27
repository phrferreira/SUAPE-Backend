import logging
from collections.abc import Callable, Collection
from datetime import datetime

from suape.application.ports.aluno_repository_port import AlunoRepositoryPort
from suape.application.ports.evento_repository_port import EventoRepositoryPort
from suape.application.ports.snapshot_repository_port import SnapshotRepositoryPort
from suape.application.use_cases.enviar_avisos import EnviarAvisos
from suape.domain.datas import FUSO
from suape.domain.reminders.registro import gerar_lembretes
from suape.domain.tipo_aviso import TipoAviso

log = logging.getLogger(__name__)


class EnviarResumo:
    """Monta o resumo de quem já chegou na hora escolhida, uma vez por dia, sem chamar o SUAP."""

    def __init__(
        self,
        alunos: AlunoRepositoryPort,
        snapshots: SnapshotRepositoryPort,
        eventos: EventoRepositoryPort,
        enviar_avisos: EnviarAvisos,
        limites_frequencia: Collection[int],
        agora: Callable[[], datetime],
    ) -> None:
        self._alunos = alunos
        self._snapshots = snapshots
        self._eventos = eventos
        self._enviar_avisos = enviar_avisos
        self._limites_frequencia = limites_frequencia
        self._agora = agora

    async def executar(self) -> None:
        agora = self._agora().astimezone(FUSO)
        total = 0
        for aluno_id in await self._alunos.listar_para_resumo(agora):
            try:
                total += await self._montar(aluno_id, agora)
            except Exception:
                # O problema de um aluno não pode parar o resumo dos outros
                log.exception("Falha ao montar o resumo do aluno %s", aluno_id)
        if total:
            log.info("Resumo do dia: %s lembretes novos", total)
            await self._enviar_avisos.executar()

    async def _montar(self, aluno_id: int, agora: datetime) -> int:
        cadastro = await self._alunos.obter(aluno_id)
        if cadastro is None:
            return 0
        lembretes = gerar_lembretes(
            await self._snapshots.obter(aluno_id),
            {tipo for tipo, ativo in cadastro.preferencias.items() if ativo},
            agora.date(),
            self._limites_frequencia,
            await self._eventos.chaves_enviadas(aluno_id, TipoAviso.FREQUENCIA_BAIXA),
        )
        return await self._eventos.salvar_resumo(aluno_id, lembretes, agora)
