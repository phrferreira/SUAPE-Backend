from cryptography.fernet import Fernet, MultiFernet

from suape.application.ports.cifra_port import CifraPort


class FernetCifraAdapter(CifraPort):
    """Cifra os tokens do SUAP antes de irem para o banco.

    Recebe uma ou mais chaves Fernet separadas por vírgula. A primeira cifra; todas
    decifram, o que permite trocar a chave sem derrubar o login de ninguém.
    """

    def __init__(self, chaves: str) -> None:
        self._fernet = MultiFernet([Fernet(c.strip()) for c in chaves.split(",") if c.strip()])

    def cifrar(self, texto: str) -> str:
        return self._fernet.encrypt(texto.encode()).decode()

    def decifrar(self, cifrado: str) -> str:
        return self._fernet.decrypt(cifrado.encode()).decode()
