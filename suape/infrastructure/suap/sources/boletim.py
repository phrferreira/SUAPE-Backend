import re
from typing import Any

from suape.application.erros import RespostaInesperada
from suape.infrastructure.suap.sources.campos import identificador, nota, obrigatorio, texto

# Nome guardado no snapshot -> campo do SUAP
ETAPAS = {
    "etapa_1": "nota_etapa_1",
    "etapa_2": "nota_etapa_2",
    "etapa_3": "nota_etapa_3",
    "etapa_4": "nota_etapa_4",
    "avaliacao_final": "nota_avaliacao_final",
}

# O boletim traz "TEC.0001 - Banco de Dados"; a lista de diários, só o nome
CODIGO_NO_NOME = re.compile(r"^\w+\.\d+\s*-\s*")


def caminho(chave: str) -> str:
    ano, periodo = chave.split(".")
    return f"/api/ensino/meu-boletim/{ano}/{periodo}/"


def normalizar(itens: list[Any]) -> dict[str, Any]:
    return {identificador(item, "codigo_diario"): _disciplina(item) for item in itens}


def _disciplina(item: dict[str, Any]) -> dict[str, Any]:
    if not any(campo in item for campo in ETAPAS.values()):
        raise RespostaInesperada("faltam os campos de nota")
    notas = {etapa: nota(_valor(item.get(campo))) for etapa, campo in ETAPAS.items()}
    notas["media_final"] = nota(item.get("media_final_disciplina"))
    return {
        "disciplina": CODIGO_NO_NOME.sub("", texto(obrigatorio(item, "disciplina")) or ""),
        "situacao": texto(obrigatorio(item, "situacao")),
        "faltas": obrigatorio(item, "numero_faltas"),
        "frequencia": item.get("percentual_carga_horaria_frequentada"),
        "notas": notas,
    }


def _valor(etapa: Any) -> Any:
    return obrigatorio(etapa, "nota") if etapa is not None else None
