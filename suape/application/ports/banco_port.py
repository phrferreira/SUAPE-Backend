from abc import ABC, abstractmethod


class BancoPort(ABC):
    @abstractmethod
    async def esta_disponivel(self) -> bool: ...
