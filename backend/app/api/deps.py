"""Dependências compartilhadas pelas rotas."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.clients.embeddings import EmbeddingClient
from app.clients.voyage import open_voyage_client
from app.core.config import get_settings
from app.db.models import EMBEDDING_DIMENSIONS
from app.db.session import get_session


def get_embedding_client() -> Iterator[EmbeddingClient]:
    """Entrega um cliente por requisição e fecha as conexões no final."""
    settings = get_settings()
    with open_voyage_client(
        api_key=settings.voyage_api_key,
        base_url=settings.voyage_base_url,
        model=settings.embedding_model,
        dimensions=EMBEDDING_DIMENSIONS,
    ) as client:
        yield client


SessionDep = Annotated[Session, Depends(get_session)]
EmbeddingClientDep = Annotated[EmbeddingClient, Depends(get_embedding_client)]
