"""Falhas esperadas dos casos de uso, que a apresentação traduz para o aluno."""


class LoginRecusado(Exception):
    """O SUAP não aceitou o código ou o token.

    `motivo` é o código de erro do OAuth, como `invalid_grant`.
    """

    def __init__(self, mensagem: str = "", motivo: str | None = None) -> None:
        super().__init__(mensagem)
        self.motivo = motivo


class SuapIndisponivel(Exception):
    """O SUAP não respondeu, ou respondeu algo que não dá para usar."""


class AlunoNaoEncontrado(Exception):
    pass


class PrecisaEntrarDeNovo(Exception):
    """O acesso ao SUAP venceu: só um novo login reativa os avisos."""


class SuapLimitou(SuapIndisponivel):
    """O SUAP pediu para diminuir as chamadas (HTTP 429)."""


class TokenVencido(Exception):
    """O SUAP não aceitou o access token (HTTP 401)."""


class RotaNegada(Exception):
    """O SUAP negou a rota ou ela não existe para este aluno (HTTP 403 ou 404)."""


class RespostaInesperada(Exception):
    """O SUAP mudou o formato da resposta: é preciso ajustar o normalizador."""


class FalhaNoEnvio(Exception):
    """O serviço de e-mail não aceitou a mensagem."""


class EnvioNaoConfigurado(Exception):
    """Faltam as credenciais do serviço de e-mail."""


class TermoNaoAceito(Exception):
    """O aluno ainda não aceitou a versão atual do termo."""


class LinkInvalido(Exception):
    """O link do e-mail foi alterado, venceu ou já foi usado."""


class PedidoRecente(Exception):
    """O aluno acabou de pedir uma troca de e-mail."""
