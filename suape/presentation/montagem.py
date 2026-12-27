"""Peças que a API e o worker montam do mesmo jeito."""

import logging
from datetime import UTC, datetime
from urllib.parse import urljoin

from suape.infrastructure.config import Config
from suape.infrastructure.email.conteudo import MontadorDeEmail
from suape.infrastructure.email.resend_notificador_adapter import ResendNotificadorAdapter
from suape.infrastructure.security.hmac_link_adapter import HmacLinkAdapter

log = logging.getLogger(__name__)


def agora_utc() -> datetime:
    return datetime.now(UTC)


def criar_links(config: Config) -> HmacLinkAdapter:
    # A API fica um nível acima do /auth/callback cadastrado no SUAP
    url_api = urljoin(config.suap_redirect_uri, "..")
    return HmacLinkAdapter(config.chaves_cifra.get_secret_value(), url_api)


def criar_notificador(config: Config) -> ResendNotificadorAdapter | None:
    if not config.resend_api_key or not config.email_remetente:
        log.warning("RESEND_API_KEY ou EMAIL_REMETENTE vazio: nenhum e-mail será enviado")
        return None
    montador = MontadorDeEmail(
        suap_url=config.suap_url,
        front_url=config.front_url,
        # /auth/login fica ao lado do /auth/callback cadastrado no SUAP
        url_login=urljoin(config.suap_redirect_uri, "login"),
    )
    return ResendNotificadorAdapter(
        api_key=config.resend_api_key.get_secret_value(),
        remetente=config.email_remetente,
        montador=montador,
        links=criar_links(config),
    )
