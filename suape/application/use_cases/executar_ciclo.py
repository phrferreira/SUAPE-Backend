import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from suape.application.ports.aluno_repository_port import AlunoRepositoryPort
from suape.application.ports.ciclo_repository_port import CicloRepositoryPort, ResumoCiclo
from suape.application.ports.evento_repository_port import EventoRepositoryPort
from suape.application.use_cases.consultar_aluno import FOLGA, ConsultarAluno, SuapForaDoAr
from suape.application.use_cases.enviar_avisos import EnviarAvisos

log = logging.getLogger(__name__)

GUARDAR_POR = timedelta(days=90)
# Sem a chave antiga, o mesmo aviso sairia de novo num curso de período anual
GUARDAR_FREQUENCIA_POR = timedelta(days=400)
ESPERA_INICIAL = timedelta(minutes=30)
ESPERA_MAXIMA = timedelta(hours=4)


class ExecutarCiclo:
    """Um ciclo do worker: consulta aluno por aluno, envia os avisos e registra o ciclo."""

    def __init__(
        self,
        alunos: AlunoRepositoryPort,
        eventos: EventoRepositoryPort,
        ciclos: CicloRepositoryPort,
        consultar_aluno: ConsultarAluno,
        enviar_avisos: EnviarAvisos,
        agora: Callable[[], datetime],
    ) -> None:
        self._alunos = alunos
        self._eventos = eventos
        self._ciclos = ciclos
        self._consultar_aluno = consultar_aluno
        self._enviar_avisos = enviar_avisos
        self._agora = agora
        self._espera = ESPERA_INICIAL
        self._pausado_ate: datetime | None = None

    async def executar(self) -> None:
        ciclo = ResumoCiclo(iniciado_em=self._agora())
        if self._pausado_ate is None or self._pausado_ate <= ciclo.iniciado_em:
            await self._consultar(ciclo)
        else:
            log.info("Consultas ao SUAP pausadas até %s", self._pausado_ate)

        await self._enviar_avisos.executar()

        terminado_em = self._agora()
        await self._ciclos.registrar(ciclo, terminado_em)
        await self._eventos.apagar_anteriores_a(
            terminado_em - GUARDAR_POR, terminado_em - GUARDAR_FREQUENCIA_POR
        )
        await self._ciclos.apagar_anteriores_a(terminado_em - GUARDAR_POR)
        log.info(
            "Ciclo: %s alunos, %s consultas, %s falhas, %s avisos novos",
            ciclo.alunos,
            ciclo.consultas,
            ciclo.falhas,
            ciclo.eventos,
        )

    async def _consultar(self, ciclo: ResumoCiclo) -> None:
        for aluno_id in await self._alunos.listar_ativos():
            ciclo.alunos += 1
            try:
                await self._consultar_aluno.executar(aluno_id, ciclo)
            except SuapForaDoAr as erro:
                self._pausado_ate = ciclo.iniciado_em + self._espera - FOLGA
                self._espera = min(self._espera * 2, ESPERA_MAXIMA)
                log.error("SUAP fora do ar (%s): pausa até %s", erro, self._pausado_ate)
                return
            except Exception:
                # O problema de um aluno não pode parar os avisos dos outros
                ciclo.falhas += 1
                log.exception("Falha ao consultar o aluno %s", aluno_id)
        self._pausado_ate = None
        self._espera = ESPERA_INICIAL
