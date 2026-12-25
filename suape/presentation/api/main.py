from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from suape.application.use_cases.verificar_saude import VerificarSaude
from suape.infrastructure.config import Config, obter_config
from suape.infrastructure.database.banco_adapter import BancoAdapter
from suape.infrastructure.database.sessao import criar_engine, criar_fabrica_sessao
from suape.infrastructure.security.fernet_cifra_adapter import FernetCifraAdapter
from suape.presentation.api.routes import saude


def criar_app(config: Config | None = None) -> FastAPI:
    config = config or obter_config()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        app.state.cifra = FernetCifraAdapter(config.chaves_cifra.get_secret_value())
        engine = criar_engine(config.database_url.get_secret_value())
        app.state.verificar_saude = VerificarSaude(BancoAdapter(criar_fabrica_sessao(engine)))
        yield
        await engine.dispose()

    app = FastAPI(title="SUAPE", lifespan=ciclo_de_vida)
    app.include_router(saude.router)
    return app
