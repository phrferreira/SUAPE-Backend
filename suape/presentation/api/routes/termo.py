from fastapi import APIRouter
from pydantic import BaseModel

from suape.domain import termo
from suape.presentation.api.dependencias import ConfigDep

router = APIRouter(tags=["termo"])


class TermoResposta(BaseModel):
    versao: str
    texto: str
    contato: str | None


@router.get("/termo")
async def ver_termo(config: ConfigDep) -> TermoResposta:
    """O site mostra o texto e manda a versão aceita em `/auth/login?termo=`."""
    return TermoResposta(versao=termo.VERSAO, texto=termo.TEXTO, contato=config.email_contato)
