import asyncio
import logging
from datetime import UTC, datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from suape.application.use_cases.executar_ciclo import ExecutarCiclo
from suape.infrastructure.config import Config, obter_config


def criar_agendador(config: Config) -> AsyncIOScheduler:
    agendador = AsyncIOScheduler(timezone="America/Fortaleza")
    agendador.add_job(
        ExecutarCiclo().executar,
        "interval",
        minutes=config.ciclo_minutos,
        id="ciclo",
        next_run_time=datetime.now(UTC),
        max_instances=1,
        coalesce=True,
    )
    return agendador


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    agendador = criar_agendador(obter_config())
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
