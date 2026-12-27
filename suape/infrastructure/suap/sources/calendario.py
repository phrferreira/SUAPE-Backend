"""Só pela documentação: o formato ainda não foi visto com dados reais."""

from typing import Any

from suape.infrastructure.suap.sources.campos import obrigatorio, texto

# Nome guardado no snapshot -> campo do SUAP. As etapas 2 a 4 dependem do tipo do curso
MARCOS = {
    "fim_etapa_2": "data_fim_etapa_2",
    "fim_etapa_3": "data_fim_etapa_3",
    "fim_etapa_4": "data_fim_etapa_4",
    "inicio_prova_final": "data_inicio_prova_final",
    "inicio_trancamento": "data_inicio_trancamento",
    "fim_trancamento": "data_fim_trancamento",
}


def caminho(chave: str) -> str:
    ano, periodo = chave.split(".")
    return f"/api/ensino/meu-calendario-academico/{ano}/{periodo}/"


def normalizar(resposta: dict[str, Any]) -> dict[str, Any]:
    # O fim da etapa 1 é obrigatório na documentação: se sumir, o formato mudou
    return {
        "fim_etapa_1": texto(obrigatorio(resposta, "data_fim_etapa_1")),
        **{marco: texto(resposta.get(campo)) for marco, campo in MARCOS.items()},
    }
