from typing import Any

from suape.application.erros import RespostaInesperada
from suape.infrastructure.suap.sources.campos import identificador, obrigatorio, texto

CAMINHO_PERIODOS = "/api/ensino/meus-periodos-letivos/"


def caminho(periodo: str) -> str:
    return f"/api/ensino/diarios/{periodo}/"


def normalizar_periodos(itens: list[Any]) -> list[str]:
    """Do mais recente para o mais antigo, no formato "2026.1"."""
    try:
        pares = {
            (int(obrigatorio(i, "ano_letivo")), int(obrigatorio(i, "periodo_letivo")))
            for i in itens
        }
    except (TypeError, ValueError):
        raise RespostaInesperada("período letivo não é número") from None
    return [f"{ano}.{periodo}" for ano, periodo in sorted(pares, reverse=True)]


def normalizar(itens: list[Any]) -> dict[str, str | None]:
    return {identificador(item): _nome(item.get("disciplina")) for item in itens}


def _nome(disciplina: Any) -> str | None:
    if isinstance(disciplina, dict):
        return texto(disciplina.get("descricao")) or texto(disciplina.get("sigla"))
    return texto(disciplina)
