from typing import Any

from suape.domain.alerts.itens_novos import comparar as comparar


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"avaliacao:{mudanca['id']}"
