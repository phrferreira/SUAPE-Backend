import logging
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)

FUSO = ZoneInfo("America/Fortaleza")
# Dia primeiro, como o SUAP mostra nas telas; a documentação da API só diz que é texto
DIA_PRIMEIRO = re.compile(r"^(\d{2})/(\d{2})/(\d{4})\b")


def ler_data(valor: str | None) -> date | None:
    """O dia em Fortaleza, ou None se o texto não for uma data conhecida."""
    if not valor:
        return None
    if partes := DIA_PRIMEIRO.match(valor):
        dia, mes, ano = partes.groups()
        valor = f"{ano}-{mes}-{dia}"
    try:
        quando = datetime.fromisoformat(valor)
    except ValueError:
        # O lembrete não sai: melhor aparecer no log do que sumir em silêncio
        log.warning("Data do SUAP num formato desconhecido")
        return None
    return (quando.astimezone(FUSO) if quando.tzinfo else quando).date()


def dias_ate(valor: str | None, hoje: date) -> int | None:
    data = ler_data(valor)
    return (data - hoje).days if data else None
