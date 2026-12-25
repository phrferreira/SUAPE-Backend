import base64
import hashlib
import secrets
from dataclasses import dataclass, field

from suape.application.ports.suap_auth_port import SuapAuthPort


@dataclass(frozen=True)
class LoginIniciado:
    url: str
    estado: str = field(repr=False)
    verificador: str = field(repr=False)


class IniciarLogin:
    """Prepara a ida ao SUAP com `state` (contra CSRF) e PKCE."""

    def __init__(self, suap: SuapAuthPort) -> None:
        self._suap = suap

    def executar(self) -> LoginIniciado:
        estado = secrets.token_urlsafe(32)
        verificador = secrets.token_urlsafe(64)
        resumo = hashlib.sha256(verificador.encode()).digest()
        desafio = base64.urlsafe_b64encode(resumo).rstrip(b"=").decode()
        return LoginIniciado(self._suap.url_autorizacao(estado, desafio), estado, verificador)
