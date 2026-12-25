from abc import ABC, abstractmethod


class CifraPort(ABC):
    @abstractmethod
    def cifrar(self, texto: str) -> str: ...

    @abstractmethod
    def decifrar(self, cifrado: str) -> str: ...
