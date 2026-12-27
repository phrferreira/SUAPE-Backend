from functools import lru_cache
from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: SecretStr
    chaves_cifra: SecretStr

    suap_url: str = "https://suap.ifrn.edu.br"
    suap_client_id: str | None = None
    suap_client_secret: SecretStr | None = None
    suap_redirect_uri: str = "http://localhost:8000/auth/callback"

    front_url: str = "http://localhost:5173"

    resend_api_key: SecretStr | None = None
    email_remetente: str | None = None
    # Aparece no termo, para pedidos sobre dados pessoais
    email_contato: str | None = None

    ciclo_minutos: int = Field(default=30, ge=1)
    # Espera antes de cada chamada do worker, para não martelar o SUAP
    suap_pausa_segundos: float = Field(default=1, ge=0)
    # Em %: o resumo avisa uma vez quando a frequência cai abaixo de cada um
    limites_frequencia: tuple[Annotated[int, Field(ge=1, le=100)], ...] = (80, 75)


@lru_cache
def obter_config() -> Config:
    return Config()
