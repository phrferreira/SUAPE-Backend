from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from suape.application.use_cases.apagar_conta import ApagarConta
from suape.application.use_cases.atualizar_cadastro import AtualizarCadastro
from suape.application.use_cases.concluir_login import ConcluirLogin
from suape.application.use_cases.confirmar_email import ConfirmarEmail
from suape.application.use_cases.iniciar_login import IniciarLogin
from suape.application.use_cases.obter_cadastro import ObterCadastro
from suape.application.use_cases.pedir_troca_de_email import PedirTrocaDeEmail
from suape.application.use_cases.verificar_saude import VerificarSaude
from suape.application.use_cases.verificar_worker import VerificarWorker
from suape.infrastructure.config import Config, obter_config
from suape.infrastructure.database.aluno_repository_adapter import AlunoRepositoryAdapter
from suape.infrastructure.database.banco_adapter import BancoAdapter
from suape.infrastructure.database.ciclo_repository_adapter import CicloRepositoryAdapter
from suape.infrastructure.database.sessao import criar_engine, criar_fabrica_sessao
from suape.infrastructure.security.fernet_cifra_adapter import FernetCifraAdapter
from suape.infrastructure.suap.suap_auth_adapter import SuapAuthAdapter
from suape.presentation.api.cookies import CookieCifrado
from suape.presentation.api.logs import proteger_log_de_acesso
from suape.presentation.api.routes import cadastro, links, login, saude, termo
from suape.presentation.montagem import agora_utc, criar_links, criar_notificador


def criar_app(
    config: Config | None = None, transporte_suap: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    """`transporte_suap` troca a rede por respostas falsas nos testes."""
    config = config or obter_config()
    proteger_log_de_acesso()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
        cifra = FernetCifraAdapter(config.chaves_cifra.get_secret_value())
        engine = criar_engine(config.database_url.get_secret_value())
        fabrica_sessao = criar_fabrica_sessao(engine)
        alunos = AlunoRepositoryAdapter(fabrica_sessao, cifra)
        http = httpx.AsyncClient(base_url=config.suap_url, timeout=15, transport=transporte_suap)

        app.state.config = config
        app.state.verificar_saude = VerificarSaude(BancoAdapter(fabrica_sessao))
        app.state.verificar_worker = VerificarWorker(
            CicloRepositoryAdapter(fabrica_sessao),
            limite=timedelta(minutes=config.ciclo_minutos + 5),
            agora=agora_utc,
        )
        app.state.obter_cadastro = ObterCadastro(alunos)
        app.state.atualizar_cadastro = AtualizarCadastro(alunos)
        links_assinados = criar_links(config)
        app.state.pedir_troca_de_email = PedirTrocaDeEmail(
            alunos, links_assinados, criar_notificador(config), agora_utc
        )
        app.state.confirmar_email = ConfirmarEmail(alunos, links_assinados, agora_utc)
        app.state.apagar_conta = ApagarConta(alunos, links_assinados)
        app.state.iniciar_login = app.state.concluir_login = None
        if config.suap_client_id and config.suap_client_secret:
            suap = SuapAuthAdapter(
                http,
                client_id=config.suap_client_id,
                client_secret=config.suap_client_secret.get_secret_value(),
                redirect_uri=config.suap_redirect_uri,
            )
            app.state.iniciar_login = IniciarLogin(suap)
            app.state.concluir_login = ConcluirLogin(suap, alunos, agora_utc)

        seguro = config.suap_redirect_uri.startswith("https://")
        app.state.cookie_login = CookieCifrado(
            cifra, "suape_login", validade=timedelta(minutes=10), caminho="/auth", seguro=seguro
        )
        app.state.cookie_sessao = CookieCifrado(
            cifra, "suape_sessao", validade=timedelta(days=30), caminho="/", seguro=seguro
        )
        yield
        await http.aclose()
        await engine.dispose()

    app = FastAPI(title="SUAPE", lifespan=ciclo_de_vida)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[config.front_url.rstrip("/")],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.include_router(saude.router)
    app.include_router(login.router)
    app.include_router(cadastro.router)
    app.include_router(termo.router)
    app.include_router(links.router)
    return app
