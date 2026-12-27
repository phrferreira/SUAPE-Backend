from typing import Annotated

from fastapi import Depends, HTTPException, Request

from suape.application.use_cases.apagar_conta import ApagarConta
from suape.application.use_cases.atualizar_cadastro import AtualizarCadastro
from suape.application.use_cases.concluir_login import ConcluirLogin
from suape.application.use_cases.confirmar_email import ConfirmarEmail
from suape.application.use_cases.iniciar_login import IniciarLogin
from suape.application.use_cases.obter_cadastro import ObterCadastro
from suape.application.use_cases.pedir_troca_de_email import PedirTrocaDeEmail
from suape.application.use_cases.verificar_saude import VerificarSaude
from suape.application.use_cases.verificar_worker import VerificarWorker
from suape.infrastructure.config import Config
from suape.presentation.api.cookies import CookieCifrado


def obter_verificar_saude(request: Request) -> VerificarSaude:
    return request.app.state.verificar_saude


def obter_verificar_worker(request: Request) -> VerificarWorker:
    return request.app.state.verificar_worker


def obter_config_app(request: Request) -> Config:
    return request.app.state.config


def obter_iniciar_login(request: Request) -> IniciarLogin:
    if request.app.state.iniciar_login is None:
        raise HTTPException(status_code=503, detail="Login com o SUAP não configurado")
    return request.app.state.iniciar_login


def obter_concluir_login(request: Request) -> ConcluirLogin:
    if request.app.state.concluir_login is None:
        raise HTTPException(status_code=503, detail="Login com o SUAP não configurado")
    return request.app.state.concluir_login


def obter_obter_cadastro(request: Request) -> ObterCadastro:
    return request.app.state.obter_cadastro


def obter_atualizar_cadastro(request: Request) -> AtualizarCadastro:
    return request.app.state.atualizar_cadastro


def obter_pedir_troca_de_email(request: Request) -> PedirTrocaDeEmail:
    return request.app.state.pedir_troca_de_email


def obter_confirmar_email(request: Request) -> ConfirmarEmail:
    return request.app.state.confirmar_email


def obter_apagar_conta(request: Request) -> ApagarConta:
    return request.app.state.apagar_conta


def obter_cookie_login(request: Request) -> CookieCifrado:
    return request.app.state.cookie_login


def obter_cookie_sessao(request: Request) -> CookieCifrado:
    return request.app.state.cookie_sessao


VerificarSaudeDep = Annotated[VerificarSaude, Depends(obter_verificar_saude)]
VerificarWorkerDep = Annotated[VerificarWorker, Depends(obter_verificar_worker)]
ConfigDep = Annotated[Config, Depends(obter_config_app)]
IniciarLoginDep = Annotated[IniciarLogin, Depends(obter_iniciar_login)]
ConcluirLoginDep = Annotated[ConcluirLogin, Depends(obter_concluir_login)]
ObterCadastroDep = Annotated[ObterCadastro, Depends(obter_obter_cadastro)]
AtualizarCadastroDep = Annotated[AtualizarCadastro, Depends(obter_atualizar_cadastro)]
PedirTrocaDeEmailDep = Annotated[PedirTrocaDeEmail, Depends(obter_pedir_troca_de_email)]
ConfirmarEmailDep = Annotated[ConfirmarEmail, Depends(obter_confirmar_email)]
ApagarContaDep = Annotated[ApagarConta, Depends(obter_apagar_conta)]
CookieLoginDep = Annotated[CookieCifrado, Depends(obter_cookie_login)]
CookieSessaoDep = Annotated[CookieCifrado, Depends(obter_cookie_sessao)]


def obter_aluno_id(request: Request, cookie: CookieSessaoDep) -> int:
    sessao = cookie.ler(request)
    if sessao is None:
        raise HTTPException(status_code=401, detail="Entre com o SUAP")
    return sessao["aluno_id"]


AlunoIdDep = Annotated[int, Depends(obter_aluno_id)]
