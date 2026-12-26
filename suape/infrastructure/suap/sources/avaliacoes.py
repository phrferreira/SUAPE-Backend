"""Só pela documentação: o formato ainda não foi visto com dados reais."""

from typing import Any

from suape.infrastructure.suap.sources.campos import identificador, obrigatorio, texto


def caminho(chave: str) -> str:
    return "/api/ensino/minhas-proximas-avaliacoes/"


def normalizar(itens: list[Any]) -> dict[str, Any]:
    return {
        identificador(item): {
            # A descrição pode vir vazia; a sigla é o único texto obrigatório
            "nome": texto(item.get("descricao"))
            or texto(item.get("tipo"))
            or texto(obrigatorio(item, "sigla")),
            "data": data,
            "diario": texto(item.get("diario")),
            "peso": texto(item.get("peso")),
        }
        for item in itens
        # Sem data ainda não está marcada: fora da foto, o aviso sai quando a data aparecer
        if (data := texto(obrigatorio(item, "data")))
    }
