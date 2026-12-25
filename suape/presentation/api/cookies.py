"""Cookies cifrados: o do login em andamento e o da sessão do aluno."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from cryptography.fernet import InvalidToken
from fastapi import Request, Response

from suape.application.ports.cifra_port import CifraPort


class CookieCifrado:
    def __init__(
        self, cifra: CifraPort, nome: str, *, validade: timedelta, caminho: str, seguro: bool
    ) -> None:
        self._cifra = cifra
        self._nome = nome
        self._validade = validade
        self._opcoes = {"path": caminho, "httponly": True, "samesite": "lax", "secure": seguro}

    def gravar(self, resposta: Response, dados: dict[str, Any]) -> None:
        # O nome vai junto para um cookie não ser aceito no lugar do outro
        expira_em = (datetime.now(UTC) + self._validade).timestamp()
        conteudo = json.dumps({"cookie": self._nome, "expira_em": expira_em, "dados": dados})
        resposta.set_cookie(
            self._nome,
            self._cifra.cifrar(conteudo),
            max_age=int(self._validade.total_seconds()),
            **self._opcoes,
        )

    def ler(self, request: Request) -> dict[str, Any] | None:
        valor = request.cookies.get(self._nome)
        if not valor:
            return None
        try:
            conteudo = json.loads(self._cifra.decifrar(valor))
        except (InvalidToken, ValueError):
            return None
        if conteudo.get("cookie") != self._nome:
            return None
        if conteudo["expira_em"] <= datetime.now(UTC).timestamp():
            return None
        return conteudo["dados"]

    def apagar(self, resposta: Response) -> None:
        resposta.delete_cookie(self._nome, **self._opcoes)
