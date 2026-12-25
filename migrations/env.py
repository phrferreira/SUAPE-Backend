import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from suape.infrastructure.config import obter_config
from suape.infrastructure.database import modelos  # noqa: F401  registra as tabelas em Base
from suape.infrastructure.database.base import Base

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

URL = obter_config().database_url.get_secret_value()


def migrar(conexao: Connection) -> None:
    context.configure(connection=conexao, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def migrar_online() -> None:
    engine = create_async_engine(URL, poolclass=NullPool)
    async with engine.connect() as conexao:
        await conexao.run_sync(migrar)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(url=URL, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(migrar_online())
