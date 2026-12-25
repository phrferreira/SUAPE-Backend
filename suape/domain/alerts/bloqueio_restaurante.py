from typing import Any


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    if antigo.get("bloqueado") is False and novo.get("bloqueado") is True:
        return [{"motivo": novo["motivo"], "desbloqueio": novo["desbloqueio"]}]
    return []


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"bloqueio_restaurante:{foto}"
