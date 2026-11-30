"""Configuração usada pelo Alembic ao executar as migrações."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import URL, create_engine, pool

from app.core.config import get_settings

# Importar os modelos registra as tabelas em Base.metadata
from app.db import models  # noqa: F401
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    # Mantém ativos os loggers já criados pela aplicação e pelos testes
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def get_database_url() -> URL:
    """Usa a URL informada pelos testes ou, por padrão, a das configurações."""
    url: URL | None = config.attributes.get("database_url")
    return url if url is not None else get_settings().database_url


def run_migrations_offline() -> None:
    """Gera o SQL sem se conectar ao banco (opção ``--sql``)."""
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Conecta ao banco e executa as migrações."""
    # NullPool: o comando é curto e não precisa manter conexões abertas
    engine = create_engine(get_database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
