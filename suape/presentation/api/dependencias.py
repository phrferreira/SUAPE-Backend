from typing import Annotated

from fastapi import Depends, Request

from suape.application.use_cases.verificar_saude import VerificarSaude


def obter_verificar_saude(request: Request) -> VerificarSaude:
    return request.app.state.verificar_saude


VerificarSaudeDep = Annotated[VerificarSaude, Depends(obter_verificar_saude)]
