import base64
import hashlib
import hmac
import json
from datetime import datetime
from typing import Any
from urllib.parse import urlencode

from suape.application.erros import LinkInvalido
from suape.application.ports.link_port import LinkPort

DESCADASTRO = "descadastro"
CONFIRMACAO = "confirmar-email"


class HmacLinkAdapter(LinkPort):
    """Assina os links com as mesmas chaves da cifra: a primeira assina, todas conferem.

    Não usa Fernet porque ele muda a cada chamada, e o reenvio de um lote precisa sair igual
    para o Resend reconhecer a repetição.
    """

    def __init__(self, chaves: str, url_api: str) -> None:
        self._chaves = [
            # Chave derivada: a mesma nunca serve para cifrar e para assinar
            hmac.digest(chave.strip().encode(), b"suape-links", "sha256")
            for chave in chaves.split(",")
            if chave.strip()
        ]
        self._url_api = url_api.rstrip("/")

    def descadastro(self, aluno_id: int) -> str:
        return self._url(DESCADASTRO, {"aluno": aluno_id})

    def confirmacao(self, aluno_id: int, email: str, expira_em: datetime) -> str:
        dados = {
            "aluno": aluno_id,
            "email": _resumo(email),
            "expira": int(expira_em.timestamp()),
        }
        return self._url(CONFIRMACAO, dados)

    def ler_descadastro(self, token: str) -> int:
        return self._ler(DESCADASTRO, token)["aluno"]

    def ler_confirmacao(self, token: str, agora: datetime) -> int:
        dados = self._ler(CONFIRMACAO, token)
        if dados["expira"] <= agora.timestamp():
            raise LinkInvalido
        return dados["aluno"]

    def confirma(self, token: str, email: str) -> bool:
        return hmac.compare_digest(self._ler(CONFIRMACAO, token)["email"], _resumo(email))

    def _url(self, uso: str, dados: dict[str, Any]) -> str:
        corpo = _codificar(json.dumps(dados, sort_keys=True, separators=(",", ":")).encode())
        token = f"{corpo}.{self._assinar(self._chaves[0], uso, corpo)}"
        return f"{self._url_api}/{uso}?{urlencode({'token': token})}"

    def _ler(self, uso: str, token: str) -> dict[str, Any]:
        corpo, _, assinatura = token.partition(".")
        validas = [
            hmac.compare_digest(self._assinar(chave, uso, corpo).encode(), assinatura.encode())
            for chave in self._chaves
        ]
        if not any(validas):
            raise LinkInvalido
        return json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4)))

    @staticmethod
    def _assinar(chave: bytes, uso: str, corpo: str) -> str:
        # O uso entra na assinatura para um link não ser aceito no lugar do outro
        return _codificar(hmac.digest(chave, f"{uso}.{corpo}".encode(), "sha256"))


def _codificar(conteudo: bytes) -> str:
    return base64.urlsafe_b64encode(conteudo).rstrip(b"=").decode()


def _resumo(email: str) -> str:
    """O endereço não vai aberto na URL."""
    return hashlib.sha256(email.encode()).hexdigest()
