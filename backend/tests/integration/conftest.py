"""Fixtures dos testes que usam o Postgres."""

from collections.abc import Iterator

import pytest
from alembic import command
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from tests.integration.database import alembic_config, temporary_database


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    """Cria um banco de teste por execução, usando as migrações reais."""
    with temporary_database("main") as url:
        command.upgrade(alembic_config(url), "head")
        engine = create_engine(url)
        yield engine
        engine.dispose()


@pytest.fixture
def db_session(test_engine: Engine) -> Iterator[Session]:
    """Entrega uma sessão e desfaz tudo o que o teste gravou.

    O teste roda em uma transação externa. Com ``create_savepoint``, um
    ``commit()`` ou ``rollback()`` da sessão só afeta um ponto interno, e a
    transação externa continua aberta até ser desfeita no final.
    """
    with test_engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()
