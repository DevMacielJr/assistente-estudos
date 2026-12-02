"""Criação dos clientes a partir das configurações."""

from contextlib import AbstractContextManager

from app.clients.answers import AnswerClient
from app.clients.claude import open_claude_client
from app.clients.embeddings import EmbeddingClient
from app.clients.ollama import open_ollama_client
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
    """Cria o cliente do provedor escolhido em LLM_PROVIDER.

    Os services só conhecem a interface ``AnswerClient``, então trocar de
    provedor não exige mudanças neles.

    Raises:
        AnswerNotConfiguredError: falta a chave da Anthropic (ao entrar no ``with``).
    """
    if settings.llm_provider == "anthropic":
        return open_claude_client(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
            effort=settings.anthropic_effort,
        )
    return open_ollama_client(base_url=settings.ollama_base_url, model=settings.ollama_model)
