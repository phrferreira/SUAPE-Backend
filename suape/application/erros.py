"""Falhas esperadas dos casos de uso, que a apresentação traduz para o aluno."""


class LoginRecusado(Exception):
    """O SUAP não aceitou o código ou o token."""


class SuapIndisponivel(Exception):
    """O SUAP não respondeu, ou respondeu algo que não dá para usar."""


class AlunoNaoEncontrado(Exception):
    pass


class PrecisaEntrarDeNovo(Exception):
    """O acesso ao SUAP venceu: só um novo login reativa os avisos."""
