import hashlib
import json

import resend
from resend.exceptions import NoContentError, ResendError

from suape.application.erros import FalhaNoEnvio
from suape.application.ports.evento_repository_port import Lote
from suape.application.ports.notificador_port import NotificadorPort
from suape.infrastructure.email.conteudo import MontadorDeEmail

# Trecho da mensagem do Resend -> o que conferir
CAUSAS = {
    "not verified": "o domínio de EMAIL_REMETENTE não foi verificado no Resend",
    "own email address": "sem domínio verificado, só dá para enviar ao e-mail da conta do Resend",
}


class ResendNotificadorAdapter(NotificadorPort):
    def __init__(self, *, api_key: str, remetente: str, montador: MontadorDeEmail) -> None:
        resend.api_key = api_key  # o SDK só aceita a chave global
        self._remetente = remetente
        self._montador = montador

    async def enviar(self, lote: Lote) -> None:
        conteudo = self._montador.montar(lote.nome, list(lote.eventos))
        mensagem: resend.Emails.SendParams = {
            "from": self._remetente,
            "to": [lote.email],
            "subject": conteudo.assunto,
            "html": conteudo.html,
            "text": conteudo.texto,
        }
        # O Resend ignora a repetição por 24 h, mas recusa a mesma chave com outro conteúdo
        resumo = hashlib.sha256(json.dumps(mensagem, sort_keys=True).encode()).hexdigest()[:16]
        try:
            await resend.Emails.send_async(
                mensagem, {"idempotency_key": f"avisos-{lote.id}-{resumo}"}
            )
        except ResendError as erro:
            raise FalhaNoEnvio(
                f"Resend HTTP {erro.code} ({erro.error_type}){_explicar(erro.message)}"
            ) from None
        except NoContentError:
            raise FalhaNoEnvio("Resend respondeu vazio") from None


def _explicar(mensagem: str) -> str:
    """A mensagem original pode citar o e-mail do aluno e não pode ir para o log."""
    return next((f": {causa}" for trecho, causa in CAUSAS.items() if trecho in mensagem), "")
