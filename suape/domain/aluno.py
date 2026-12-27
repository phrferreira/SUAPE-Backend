from dataclasses import dataclass
from datetime import time
from enum import StrEnum

HORA_RESUMO_PADRAO = time(7, 0)


class StatusAluno(StrEnum):
    ATIVO = "ativo"
    PAUSADO = "pausado"
    PRECISA_LOGIN = "precisa_login"


@dataclass(frozen=True)
class Aluno:
    id: int
    nome: str
    email_aviso: str | None
    status: StatusAluno
    hora_resumo: time
    # Digitado pelo aluno, à espera do clique no link enviado a ele
    email_pendente: str | None = None
    termo_versao: str | None = None
