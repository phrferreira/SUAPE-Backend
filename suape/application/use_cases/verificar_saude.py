from suape.application.ports.banco_port import BancoPort


class VerificarSaude:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    async def executar(self) -> bool:
        return await self._banco.esta_disponivel()
