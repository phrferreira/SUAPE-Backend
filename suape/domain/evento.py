from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

# Não é um TipoAviso: o aluno não pode desligar o pedido de novo login
PRECISA_LOGIN = "precisa_login"


class Entrega(StrEnum):
    IMEDIATO = "imediato"
    RESUMO = "resumo"


@dataclass(frozen=True)
class Evento:
    tipo: str
    chave_unica: str
    payload: dict[str, Any] = field(default_factory=dict)
    entrega: Entrega = Entrega.IMEDIATO
