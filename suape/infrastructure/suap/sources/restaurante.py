"""Só pela documentação: a conta testada não tinha nenhum dia registrado."""

import logging
from typing import Any

from suape.infrastructure.suap.sources.campos import booleano, lista, obrigatorio, texto

log = logging.getLogger(__name__)

SITUACOES_DE_FALTA = {"ausente", "falta_registrada"}
OUTRAS_SITUACOES = {"presente", "proximo", "sem_atendimento", "apuracao_pendente"}


def caminho(chave: str) -> str:
    return "/api/v2/restaurante/frequencia/"


def normalizar(resposta: dict[str, Any]) -> dict[str, Any]:
    """Guarda só os dias que contaram como falta, e não a frequência inteira."""
    resumo = obrigatorio(resposta, "resumo")
    bloqueio = resumo.get("bloqueio") if isinstance(resumo, dict) else None
    bloqueio = bloqueio if isinstance(bloqueio, dict) else {}
    faltas = [_falta(dia) for dia in lista(resposta, "dias") if _contou_como_falta(dia)]
    return {
        "bloqueado": booleano(resumo, "bloqueado"),
        "motivo": texto(bloqueio.get("motivo")),
        "desbloqueio": texto(bloqueio.get("data_prevista_desbloqueio")),
        # Vem null quando o campus não define limite
        "strikes_restantes": resumo.get("strikes_restantes"),
        "faltas": {f"{falta['data']}:{falta['refeicao']}": falta for falta in faltas},
    }


def _contou_como_falta(dia: Any) -> bool:
    if not booleano(dia, "conta_strike"):
        return False
    situacao = obrigatorio(dia, "situacao")
    if situacao not in SITUACOES_DE_FALTA | OUTRAS_SITUACOES:
        # O dia não entra na foto: depois de ajustar aqui, o aviso ainda sai
        log.warning("Restaurante: situacao fora da documentação, dia ignorado")
    return situacao in SITUACOES_DE_FALTA


def _falta(dia: dict[str, Any]) -> dict[str, Any]:
    return {
        "data": texto(obrigatorio(dia, "data")),
        "refeicao": texto(obrigatorio(dia, "tipo_refeicao")),
    }
