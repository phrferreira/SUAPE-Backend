import asyncio
import logging
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from suape.application.use_cases.consultar_aluno import ConsultarAluno
from suape.application.use_cases.enviar_avisos import EnviarAvisos
from suape.application.use_cases.executar_ciclo import ExecutarCiclo
from suape.infrastructure.config import Config, obter_config
from suape.infrastructure.database.aluno_repository_adapter import AlunoRepositoryAdapter
from suape.infrastructure.database.ciclo_repository_adapter import CicloRepositoryAdapter
from suape.infrastructure.database.evento_repository_adapter import EventoRepositoryAdapter
from suape.infrastructure.database.sessao import criar_engine, criar_fabrica_sessao
from suape.infrastructure.database.snapshot_repository_adapter import SnapshotRepositoryAdapter
from suape.infrastructure.email.conteudo import MontadorDeEmail
from suape.infrastructure.email.resend_notificador_adapter import ResendNotificadorAdapter
from suape.infrastructure.security.fernet_cifra_adapter import FernetCifraAdapter
from suape.infrastructure.suap.suap_auth_adapter import SuapAuthAdapter
from suape.infrastructure.suap.suap_consulta_adapter import SuapConsultaAdapter

log = logging.getLogger(__name__)


def agora_utc() -> datetime:
    return datetime.now(UTC)


def criar_notificador(config: Config) -> ResendNotificadorAdapter | None:
    if not config.resend_api_key or not config.email_remetente:
        log.warning("RESEND_API_KEY ou EMAIL_REMETENTE vazio: os avisos ficam guardados no banco")
        return None
    montador = MontadorDeEmail(
        suap_url=config.suap_url,
        front_url=config.front_url,
        # /auth/login fica ao lado do /auth/callback cadastrado no SUAP
        url_login=urljoin(config.suap_redirect_uri, "login"),
    )
    return ResendNotificadorAdapter(
        api_key=config.resend_api_key.get_secret_value(),
        remetente=config.email_remetente,
        montador=montador,
    )


@asynccontextmanager
async def montar_ciclo(
    config: Config,
    transporte_suap: httpx.AsyncBaseTransport | None = None,
    agora: Callable[[], datetime] = agora_utc,
) -> AsyncIterator[ExecutarCiclo]:
    """`transporte_suap` e `agora` são trocados nos testes."""
    if not config.suap_client_id or not config.suap_client_secret:
        raise RuntimeError("Preencha SUAP_CLIENT_ID e SUAP_CLIENT_SECRET no .env")
    engine = criar_engine(config.database_url.get_secret_value())
    fabrica_sessao = criar_fabrica_sessao(engine)
    cifra = FernetCifraAdapter(config.chaves_cifra.get_secret_value())
    alunos = AlunoRepositoryAdapter(fabrica_sessao, cifra)
    eventos = EventoRepositoryAdapter(fabrica_sessao)
    async with httpx.AsyncClient(
        base_url=config.suap_url, timeout=30, transport=transporte_suap
    ) as http:
        suap_auth = SuapAuthAdapter(
            http,
            client_id=config.suap_client_id,
            client_secret=config.suap_client_secret.get_secret_value(),
            redirect_uri=config.suap_redirect_uri,
        )
        try:
            yield ExecutarCiclo(
                alunos,
                eventos,
                CicloRepositoryAdapter(fabrica_sessao),
                ConsultarAluno(
                    alunos,
                    SnapshotRepositoryAdapter(fabrica_sessao),
                    suap_auth,
                    SuapConsultaAdapter(http, pausa=config.suap_pausa_segundos),
                    agora,
                ),
                EnviarAvisos(eventos, criar_notificador(config), agora),
                agora,
            )
        finally:
            await engine.dispose()


def criar_agendador(
    config: Config, ciclo: Callable[[], Coroutine[Any, Any, None]]
) -> AsyncIOScheduler:
    agendador = AsyncIOScheduler(timezone="America/Fortaleza")
    agendador.add_job(
        ciclo,
        "interval",
        minutes=config.ciclo_minutos,
        id="ciclo",
        next_run_time=agora_utc(),
        max_instances=1,
        coalesce=True,
        # Sem limite de atraso: o padrão de 1 s pularia o ciclo de um computador que dormiu
        misfire_grace_time=None,
    )
    return agendador


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # uma linha por chamada ao SUAP
    config = obter_config()
    async with montar_ciclo(config) as ciclo:
        agendador = criar_agendador(config, ciclo.executar)
        agendador.start()
        try:
            await asyncio.Event().wait()
        finally:
            agendador.shutdown(wait=False)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
