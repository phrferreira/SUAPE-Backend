"""Só pela documentação: a conta testada não tinha nenhuma justificativa."""

from datetime import date, timedelta
from typing import Any

from suape.infrastructure.suap.sources.campos import identificador, obrigatorio, texto

# O período padrão da rota não é documentado, e a análise pode sair no mês seguinte ao da falta
JANELA = timedelta(days=90)
# O aluno pode justificar antes uma refeição a que não vai
ADIANTE = timedelta(days=30)


def caminho(chave: str) -> str:
    return "/api/ae/falta-alimentacao/"


def parametros(hoje: date) -> dict[str, str]:
    # O SUAP responde 400 se vier só uma das duas datas
    return {
        "data_inicio": (hoje - JANELA).isoformat(),
        "data_fim": (hoje + ADIANTE).isoformat(),
    }


def normalizar(itens: list[Any]) -> dict[str, Any]:
    """O texto que o aluno escreveu não é guardado, porque pode falar de saúde."""
    return {
        identificador(item): {
            "data": texto(obrigatorio(item, "data")),
            "refeicao": texto(obrigatorio(item, "tipo_refeicao")),
            "status": status,
        }
        for item in itens
        # Sem status não há o que comparar: vale o último conhecido
        if (status := texto(obrigatorio(item, "status")))
    }
