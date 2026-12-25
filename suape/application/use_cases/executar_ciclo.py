import logging

log = logging.getLogger(__name__)


class ExecutarCiclo:
    """Consulta o SUAP e gera os avisos. As consultas entram na etapa 3."""

    async def executar(self) -> None:
        log.info("Ciclo executado: nenhuma fonte cadastrada ainda")
