"""Conexão com o banco e sessões do SQLAlchemy."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings

CONNECT_TIMEOUT_SECONDS = 5


@lru_cache
def get_engine() -> Engine:
    """Cria, no primeiro uso, o engine compartilhado pela aplicação."""
    return create_engine(
        get_settings().database_url,
        # Testa a conexão antes de usá-la; útil se o banco tiver reiniciado
        pool_pre_ping=True,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def get_session() -> Iterator[Session]:
    """Entrega uma sessão por requisição e a fecha no final."""
    with Session(get_engine()) as session:
        yield session
