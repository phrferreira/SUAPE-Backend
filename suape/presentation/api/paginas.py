"""Páginas abertas pelos links dos e-mails, que funcionam sem o site e sem login."""

from fastapi.responses import HTMLResponse
from jinja2 import Environment, PackageLoader, StrictUndefined

_PAGINA = Environment(
    loader=PackageLoader("suape.presentation.api"), autoescape=True, undefined=StrictUndefined
).get_template("pagina.html")

CABECALHOS = {
    "Cache-Control": "no-store",
    # O endereço leva o token: não pode ir para o site no Referer
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    ),
}


def pagina(
    titulo: str, texto: str, *, link_site: str, botao: str | None = None, status: int = 200
) -> HTMLResponse:
    html = _PAGINA.render(titulo=titulo, texto=texto, link_site=link_site, botao=botao)
    return HTMLResponse(html, status_code=status, headers=CABECALHOS)
