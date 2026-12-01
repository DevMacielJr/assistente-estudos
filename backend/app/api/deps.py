"""Dependências compartilhadas pelas rotas."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.clients.embeddings import EmbeddingClient
from app.clients.factory import open_embedding_client
from app.core.config import get_settings
from app.db.session import get_session


def get_embedding_client() -> Iterator[EmbeddingClient]:
    """Entrega um cliente por requisição e fecha as conexões no final."""
    with open_embedding_client(get_settings()) as client:
        yield client


SessionDep = Annotated[Session, Depends(get_session)]
EmbeddingClientDep = Annotated[EmbeddingClient, Depends(get_embedding_client)]
