"""Criação dos clientes a partir das configurações."""

from contextlib import AbstractContextManager

from app.clients.answers import AnswerClient
from app.clients.claude import open_claude_client
from app.clients.embeddings import EmbeddingClient
from app.clients.voyage import open_voyage_client
from app.core.config import Settings
from app.db.models import EMBEDDING_DIMENSIONS


def open_embedding_client(settings: Settings) -> AbstractContextManager[EmbeddingClient]:
    """Cria o cliente usado pela API e pelos comandos do terminal.

    Raises:
        EmbeddingNotConfiguredError: a chave está vazia (ao entrar no ``with``).
    """
    return open_voyage_client(
        api_key=settings.voyage_api_key,
        base_url=settings.voyage_base_url,
        model=settings.embedding_model,
        dimensions=EMBEDDING_DIMENSIONS,
    )


def open_answer_client(settings: Settings) -> AbstractContextManager[AnswerClient]:
    """Cria o cliente que gera as respostas.

    Raises:
        AnswerNotConfiguredError: a chave está vazia (ao entrar no ``with``).
    """
    return open_claude_client(
        api_key=settings.anthropic_api_key,
        model=settings.anthropic_model,
        effort=settings.anthropic_effort,
    )
