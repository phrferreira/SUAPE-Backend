from fastapi.testclient import TestClient
from pydantic import SecretStr

from suape.presentation.api.main import criar_app


def test_health_com_banco_no_ar(config):
    with TestClient(criar_app(config)) as cliente:
        resposta = cliente.get("/health")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_health_sem_banco_devolve_503(config):
    fora_do_ar = config.model_copy(
        update={"database_url": SecretStr("postgresql+asyncpg://x:x@localhost:1/x")}
    )
    with TestClient(criar_app(fora_do_ar)) as cliente:
        assert cliente.get("/health").status_code == 503
