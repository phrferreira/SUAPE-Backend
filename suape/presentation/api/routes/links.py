"""Links dos e-mails. O GET só mostra o botão: programas que abrem links não mudam nada."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from suape.application.erros import LinkInvalido
from suape.presentation.api.dependencias import (
    ApagarContaDep,
    ConfigDep,
    ConfirmarEmailDep,
    CookieSessaoDep,
)
from suape.presentation.api.paginas import pagina

router = APIRouter(tags=["links dos e-mails"], default_response_class=HTMLResponse)


def link_invalido(config: ConfigDep, texto: str) -> HTMLResponse:
    return pagina("Link inválido", texto, link_site=config.front_url, status=400)


@router.get("/descadastro")
async def ver_descadastro(
    config: ConfigDep, apagar_conta: ApagarContaDep, token: str = ""
) -> HTMLResponse:
    try:
        apagar_conta.verificar_link(token)
    except LinkInvalido:
        return link_invalido(config, "Entre no SUAPE para apagar a sua conta.")
    return pagina(
        "Apagar minha conta",
        "Os avisos param e todos os seus dados são apagados do SUAPE. Não dá para desfazer. "
        "Se quiser só uma pausa, entre no SUAPE e pause os avisos.",
        link_site=config.front_url,
        botao="Apagar conta e dados",
    )


@router.post("/descadastro")
async def descadastrar(
    config: ConfigDep,
    apagar_conta: ApagarContaDep,
    cookie_sessao: CookieSessaoDep,
    token: str = "",
) -> HTMLResponse:
    """Também atende o botão de cancelar inscrição do Gmail e de outros (RFC 8058)."""
    try:
        await apagar_conta.executar_por_link(token)
    except LinkInvalido:
        return link_invalido(config, "Entre no SUAPE para apagar a sua conta.")
    resposta = pagina(
        "Conta apagada",
        "Seus dados foram apagados do SUAPE e você não vai receber mais avisos.",
        link_site=config.front_url,
    )
    cookie_sessao.apagar(resposta)
    return resposta


@router.get("/confirmar-email")
async def ver_confirmacao(
    config: ConfigDep, confirmar_email: ConfirmarEmailDep, token: str = ""
) -> HTMLResponse:
    try:
        await confirmar_email.verificar(token)
    except LinkInvalido:
        return link_invalido(config, "Ele já foi usado ou venceu. Peça outro no SUAPE.")
    return pagina(
        "Confirmar e-mail",
        "Os avisos do SUAPE vão passar a chegar neste e-mail.",
        link_site=config.front_url,
        botao="Confirmar",
    )


@router.post("/confirmar-email")
async def confirmar(
    config: ConfigDep, confirmar_email: ConfirmarEmailDep, token: str = ""
) -> HTMLResponse:
    try:
        await confirmar_email.executar(token)
    except LinkInvalido:
        return link_invalido(config, "Ele já foi usado ou venceu. Peça outro no SUAPE.")
    return pagina(
        "E-mail confirmado",
        "Os próximos avisos chegam neste e-mail.",
        link_site=config.front_url,
    )
