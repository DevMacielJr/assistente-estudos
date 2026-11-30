"""Testes das migrações em um banco próprio."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, inspect, text
from sqlalchemy.pool import NullPool

from tests.integration.database import alembic_config, temporary_database

pytestmark = pytest.mark.integration

APP_TABLES = {"documents", "pages", "chunks"}


@pytest.fixture
def empty_database() -> Iterator[URL]:
    with temporary_database("migrations") as url:
        yield url


@pytest.fixture
def config(empty_database: URL) -> Config:
    return alembic_config(empty_database)


def get_tables(url: URL) -> set[str]:
    engine = create_engine(url, poolclass=NullPool)
    return set(inspect(engine).get_table_names())


def test_upgrade_enables_pgvector_and_creates_tables(empty_database: URL, config: Config) -> None:
    command.upgrade(config, "head")

    assert get_tables(empty_database) >= APP_TABLES
    engine = create_engine(empty_database, poolclass=NullPool)
    with engine.connect() as connection:
        extension = connection.scalar(
            text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
        )
    assert extension == "vector"


def test_migrations_can_be_reverted_and_reapplied(empty_database: URL, config: Config) -> None:
    command.upgrade(config, "head")

    command.downgrade(config, "base")
    assert not get_tables(empty_database) & APP_TABLES

    command.upgrade(config, "head")
    assert get_tables(empty_database) >= APP_TABLES


def test_models_and_migrations_are_in_sync(config: Config) -> None:
    command.upgrade(config, "head")

    # Falha se o Alembic encontrar diferenças entre os modelos e o banco.
    # Ele não compara CHECKs; essas regras são testadas em test_models.py.
    command.check(config)
