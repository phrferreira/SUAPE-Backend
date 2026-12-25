import asyncio
import os

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from suape.infrastructure.config import Config
from suape.infrastructure.database import modelos  # noqa: F401  registra as tabelas em Base
from suape.infrastructure.database.base import Base

URL_PADRAO = "postgresql+asyncpg://suape:suape@127.0.0.1:5433/suape"


async def recriar_banco(url: str, nome: str) -> str:
    servidor = create_async_engine(url, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    async with servidor.connect() as conexao:
        await conexao.execute(text(f'DROP DATABASE IF EXISTS "{nome}" WITH (FORCE)'))
        await conexao.execute(text(f'CREATE DATABASE "{nome}"'))
    url_teste = make_url(url).set(database=nome).render_as_string(hide_password=False)
    engine = create_async_engine(url_teste, poolclass=NullPool)
    async with engine.begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)
    return url_teste


@pytest.fixture(scope="session")
def url_banco() -> str:
    """Banco só dos testes, recriado a cada rodada, para nunca mexer no de desenvolvimento."""
    url = os.environ.get("DATABASE_URL", URL_PADRAO)
    return asyncio.run(recriar_banco(url, f"{make_url(url).database}_test"))


@pytest.fixture
def config(url_banco: str) -> Config:
    """Config só de teste: ignora o .env para nunca usar chaves reais."""
    return Config(
        _env_file=None,
        database_url=url_banco,
        chaves_cifra=Fernet.generate_key().decode(),
        suap_url="https://suap.teste",
        suap_client_id="id-falso",
        suap_client_secret="segredo-falso",
        suap_redirect_uri="http://testserver/auth/callback",
        front_url="http://site.teste",
    )
