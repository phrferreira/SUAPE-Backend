import hashlib
import json

import resend
from resend.exceptions import NoContentError, ResendError

from suape.application.erros import FalhaNoEnvio
from suape.application.ports.evento_repository_port import Lote
from suape.application.ports.link_port import LinkPort
from suape.application.ports.notificador_port import NotificadorPort
from suape.infrastructure.email.conteudo import Conteudo, MontadorDeEmail

# Trecho da mensagem do Resend -> o que conferir
CAUSAS = {
    "not verified": "o domínio de EMAIL_REMETENTE não foi verificado no Resend",
    "own email address": "sem domínio verificado, só dá para enviar ao e-mail da conta do Resend",
}


class ResendNotificadorAdapter(NotificadorPort):
    def __init__(
        self, *, api_key: str, remetente: str, montador: MontadorDeEmail, links: LinkPort
    ) -> None:
        resend.api_key = api_key  # o SDK só aceita a chave global
        self._remetente = remetente
        self._montador = montador
        self._links = links

    async def enviar(self, lote: Lote) -> None:
        descadastro = self._links.descadastro(lote.aluno_id)
        mensagem = self._mensagem(
            lote.email, self._montador.montar(lote.nome, list(lote.eventos), descadastro)
        )
        # Mostra o botão de cancelar inscrição no Gmail e em outros (RFC 8058)
        mensagem["headers"] = {
            "List-Unsubscribe": f"<{descadastro}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }
        # O Resend ignora a repetição por 24 h, mas recusa a mesma chave com outro conteúdo
        resumo = hashlib.sha256(json.dumps(mensagem, sort_keys=True).encode()).hexdigest()[:16]
        await self._enviar(mensagem, {"idempotency_key": f"avisos-{lote.id}-{resumo}"})

    async def enviar_confirmacao(self, email: str, link: str) -> None:
        await self._enviar(self._mensagem(email, self._montador.montar_confirmacao(link)), {})

    def _mensagem(self, email: str, conteudo: Conteudo) -> resend.Emails.SendParams:
        return {
            "from": self._remetente,
            "to": [email],
            "subject": conteudo.assunto,
            "html": conteudo.html,
            "text": conteudo.texto,
        }

    @staticmethod
    async def _enviar(
        mensagem: resend.Emails.SendParams, opcoes: resend.Emails.SendOptions
    ) -> None:
        try:
            await resend.Emails.send_async(mensagem, opcoes)
        except ResendError as erro:
            raise FalhaNoEnvio(
                f"Resend HTTP {erro.code} ({erro.error_type}){_explicar(erro.message)}"
            ) from None
        except NoContentError:
            raise FalhaNoEnvio("Resend respondeu vazio") from None


def _explicar(mensagem: str) -> str:
    """A mensagem original pode citar o e-mail do aluno e não pode ir para o log."""
    return next((f": {causa}" for trecho, causa in CAUSAS.items() if trecho in mensagem), "")
