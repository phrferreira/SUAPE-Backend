"""Só pela documentação: a conta testada não tinha nenhuma participação."""

from typing import Any

from suape.infrastructure.suap.sources.campos import (
    booleano,
    identificador,
    lista,
    obrigatorio,
    texto,
)


def caminho(chave: str) -> str:
    return "/api/ae/auxilio-alimentacao/"


def normalizar(resposta: dict[str, Any]) -> dict[str, Any]:
    participacoes = lista(resposta, "participacoes")
    # Junta as participações: trocar de programa com as mesmas refeições não é mudança
    dias: dict[str, set[str]] = {}
    for participacao in participacoes:
        for refeicao in lista(participacao, "refeicoes"):
            tipo = texto(obrigatorio(refeicao, "tipo_refeicao")) or ""
            dias.setdefault(tipo, set()).update(map(str, lista(refeicao, "dias_semana")))
    return {
        "possui": booleano(resposta, "possui_auxilio_alimentacao"),
        "participacoes": {
            identificador(p, "participacao_id"): booleano(p, "suspensa") for p in participacoes
        },
        "refeicoes": {tipo: sorted(valores) for tipo, valores in dias.items()},
    }
