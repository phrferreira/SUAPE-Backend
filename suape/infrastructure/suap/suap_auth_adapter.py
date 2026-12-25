import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from suape.application.erros import LoginRecusado, SuapIndisponivel
from suape.application.ports.suap_auth_port import DadosSuap, SuapAuthPort, TokensSuap

log = logging.getLogger(__name__)

ERROS_OAUTH = ("invalid_request", "invalid_client", "invalid_grant", "unauthorized_client")


class SuapAuthAdapter(SuapAuthPort):
    """Login OAuth2 no SUAP (authorization code com PKCE).

    As respostas trazem tokens, CPF e filiação: nunca coloque o corpo em log ou exceção.
    """

    def __init__(
        self, http: httpx.AsyncClient, *, client_id: str, client_secret: str, redirect_uri: str
    ) -> None:
        self._http = http
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = redirect_uri

    def url_autorizacao(self, estado: str, desafio: str) -> str:
        parametros = {
            "response_type": "code",
            "client_id": self._client_id,
            "redirect_uri": self._redirect_uri,
            "state": estado,
            "code_challenge": desafio,
            "code_challenge_method": "S256",
        }
        return str(self._http.base_url.join("/o/authorize/").copy_with(params=parametros))

    async def trocar_codigo(self, codigo: str, verificador: str) -> TokensSuap:
        dados = await self._pedir(
            "POST",
            "/o/token/",
            data={
                "grant_type": "authorization_code",
                "code": codigo,
                "redirect_uri": self._redirect_uri,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "code_verifier": verificador,
            },
        )
        return self._ler_tokens(dados)

    async def renovar(self, refresh_token: str) -> TokensSuap:
        try:
            dados = await self._pedir(
                "POST",
                "/o/token/",
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                },
            )
        except LoginRecusado as erro:
            if erro.motivo == "invalid_grant":
                raise
            # Problema no app OAuth (invalid_client, por exemplo): não é culpa do aluno
            raise SuapIndisponivel(f"Renovação recusada: {erro}") from None
        return self._ler_tokens(
            {**dados, "refresh_token": dados.get("refresh_token") or refresh_token}
        )

    @staticmethod
    def _ler_tokens(dados: dict[str, Any]) -> TokensSuap:
        try:
            return TokensSuap(
                access_token=dados["access_token"],
                refresh_token=dados["refresh_token"],
                expira_em=datetime.now(UTC) + timedelta(seconds=int(dados["expires_in"])),
            )
        except (KeyError, TypeError, ValueError):
            raise SuapIndisponivel("Resposta de token fora do formato esperado") from None

    async def obter_dados(self, access_token: str) -> DadosSuap:
        dados = await self._ler("/api/rh/meus-dados/", access_token)
        # A documentação diz `nome`, mas a API devolve `nome_usual`
        nome = dados.get("nome_usual") or dados.get("nome")
        if not dados.get("id") or not nome:
            raise SuapIndisponivel("Dados do aluno fora do formato esperado")
        # `email` é o acadêmico, que os alunos quase não abrem
        email = await self._email_escolar(access_token) or dados.get("email") or None
        return DadosSuap(suap_user_id=str(dados["id"]), nome=nome, email=email)

    async def _email_escolar(self, access_token: str) -> str | None:
        try:
            dados = await self._ler("/api/ensino/meus-dados-aluno/", access_token)
        except (LoginRecusado, SuapIndisponivel) as erro:
            # Não vale impedir o login por isso: o aluno pode trocar o e-mail em /me
            log.warning("E-mail escolar não obtido: %s", erro)
            return None
        return dados.get("email_escolar") or None

    async def _ler(self, caminho: str, access_token: str) -> dict[str, Any]:
        return await self._pedir(
            "GET", caminho, headers={"Authorization": f"Bearer {access_token}"}
        )

    async def _pedir(self, metodo: str, caminho: str, **opcoes: Any) -> dict[str, Any]:
        try:
            resposta = await self._http.request(metodo, caminho, **opcoes)
        except httpx.HTTPError as erro:
            raise SuapIndisponivel(f"{caminho}: {type(erro).__name__}") from None
        if resposta.status_code in (400, 401, 403):
            motivo = _motivo_oauth(resposta)
            raise LoginRecusado(f"{caminho}: HTTP {resposta.status_code} {motivo or ''}", motivo)
        if resposta.status_code != 200:
            raise SuapIndisponivel(f"{caminho}: HTTP {resposta.status_code}")
        try:
            dados = resposta.json()
        except ValueError:
            dados = None
        if not isinstance(dados, dict):
            raise SuapIndisponivel(f"{caminho}: resposta não é um objeto JSON")
        return dados


def _motivo_oauth(resposta: httpx.Response) -> str | None:
    """Só os códigos da especificação saem daqui; o resto do corpo não pode ir para o log."""
    try:
        motivo = resposta.json().get("error")
    except (ValueError, AttributeError):
        return None
    return motivo if motivo in ERROS_OAUTH else None
