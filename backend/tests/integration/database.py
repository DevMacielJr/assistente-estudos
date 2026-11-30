"""Funções para criar bancos temporários e executar migrações nos testes."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from alembic.config import Config
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def alembic_config(database_url: URL) -> Config:
    """Configura o Alembic para usar o banco informado."""
    config = Config(ALEMBIC_INI)
    config.attributes["database_url"] = database_url
    return config


@contextmanager
def temporary_database(suffix: str) -> Iterator[URL]:
    """Cria um banco vazio e o apaga no final.

    O nome sempre termina em ``_test_<suffix>``. Assim, o banco principal
    nunca é apagado.
    """
    main_url = get_settings().database_url
    test_url = main_url.set(database=f"{main_url.database}_test_{suffix}")

    # CREATE e DROP DATABASE não podem ser executados dentro de uma transação.
    # A conexão usa o banco "postgres", que existe por padrão.
    admin_engine = create_engine(
        main_url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
    )
    database_name = admin_engine.dialect.identifier_preparer.quote(str(test_url.database))
    # FORCE encerra conexões deixadas por uma execução interrompida
    drop_database = text(f"DROP DATABASE IF EXISTS {database_name} WITH (FORCE)")

    with admin_engine.connect() as connection:
        connection.execute(drop_database)
        connection.execute(text(f"CREATE DATABASE {database_name}"))
    try:
        yield test_url
    finally:
        with admin_engine.connect() as connection:
            connection.execute(drop_database)
