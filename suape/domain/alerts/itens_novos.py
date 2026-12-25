"""Comparação comum aos avisos em que só importa aparecer um id novo."""

from typing import Any


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"id": id_, **item} for id_, item in novo.items() if id_ not in antigo]
