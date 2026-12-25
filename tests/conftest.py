import os

import pytest
from cryptography.fernet import Fernet

from suape.infrastructure.config import Config

URL_PADRAO = "postgresql+asyncpg://suape:suape@localhost:5433/suape"


@pytest.fixture
def config() -> Config:
    """Config só de teste: ignora o .env para nunca usar chaves reais."""
    return Config(
        _env_file=None,
        database_url=os.environ.get("DATABASE_URL", URL_PADRAO),
        chaves_cifra=Fernet.generate_key().decode(),
    )
