import logging
import secrets

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from suape.application.erros import LoginRecusado, SuapIndisponivel, TermoNaoAceito
from suape.presentation.api.dependencias import (
    ConcluirLoginDep,
    ConfigDep,
    CookieLoginDep,
    CookieSessaoDep,
    IniciarLoginDep,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["login"])


@router.get("/login", status_code=303, response_class=RedirectResponse)
async def entrar(
    iniciar_login: IniciarLoginDep, cookie_login: CookieLoginDep, termo: str = ""
) -> RedirectResponse:
    """`termo` é a versão que o aluno aceitou no site. Quem já aceitou não precisa mandar."""
    login = iniciar_login.executar()
    resposta = RedirectResponse(login.url, status_code=303)
    cookie_login.gravar(
        resposta,
        # Cortado: um valor enorme estouraria o limite do cookie
        {"estado": login.estado, "verificador": login.verificador, "termo": termo[:20]},
    )
    return resposta


@router.get("/callback", status_code=303, response_class=RedirectResponse)
async def callback(
    request: Request,
    config: ConfigDep,
    concluir_login: ConcluirLoginDep,
    cookie_login: CookieLoginDep,
    cookie_sessao: CookieSessaoDep,
    state: str = "",
    code: str = "",
) -> RedirectResponse:
    """Retorno do SUAP. Em caso de falha, volta ao site com `?erro=`."""
    login = cookie_login.ler(request)
    aluno_id = None
    if login is None or not secrets.compare_digest(login["estado"].encode(), state.encode()):
        erro = "login_expirado"
    elif not code:
        erro = "login_cancelado"
    else:
        erro = None
        try:
            aluno_id = await concluir_login.executar(code, login["verificador"], login.get("termo"))
        except LoginRecusado as falha:
            log.warning("Login recusado pelo SUAP: %s", falha)
            erro = "login_recusado"
        except TermoNaoAceito:
            erro = "termo_pendente"
        except SuapIndisponivel as falha:
            log.warning("SUAP indisponível no login: %s", falha)
            erro = "suap_indisponivel"

    destino = config.front_url.rstrip("/") + "/"
    resposta = RedirectResponse(f"{destino}?erro={erro}" if erro else destino, status_code=303)
    cookie_login.apagar(resposta)
    if aluno_id is not None:
        cookie_sessao.gravar(resposta, {"aluno_id": aluno_id})
    return resposta


@router.post("/logout", status_code=204)
async def sair(resposta: Response, cookie_sessao: CookieSessaoDep) -> None:
    cookie_sessao.apagar(resposta)
