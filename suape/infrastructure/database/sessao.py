from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def criar_engine(database_url: str) -> AsyncEngine:
    # Sem hide_parameters, um erro de SQL levaria notas e mensagens para o log
    return create_async_engine(database_url, pool_pre_ping=True, hide_parameters=True)


def criar_fabrica_sessao(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
