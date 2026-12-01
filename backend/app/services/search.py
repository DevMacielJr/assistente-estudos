"""Busca dos chunks mais parecidos com uma pergunta."""

from sqlalchemy.orm import Session

from app.clients.embeddings import EmbeddingClient
from app.core.errors import EmptyQuestionError, QuestionTooLongError
from app.repositories import chunks
from app.repositories.chunks import FoundChunk

# Valor inicial, que será avaliado na Fase 5
TOP_K = 8
MAX_QUESTION_CHARS = 1000


def search_chunks(
    session: Session,
    embedding_client: EmbeddingClient,
    question: str,
    *,
    limit: int = TOP_K,
) -> list[FoundChunk]:
    """Retorna os chunks mais parecidos, mesmo que nenhum responda à pergunta.

    A lista só fica vazia se não houver chunks do modelo de embeddings atual.

    Raises:
        AppError: a pergunta foi recusada ou o embedding não foi gerado.
    """
    question = question.strip()
    if not question:
        raise EmptyQuestionError
    if len(question) > MAX_QUESTION_CHARS:
        raise QuestionTooLongError(MAX_QUESTION_CHARS)

    # O embedding vem antes da consulta para não manter uma conexão com o
    # banco em uso durante a chamada ao Voyage
    embedding = embedding_client.embed_query(question)
    return chunks.find_similar(
        session, embedding, embedding_model=embedding_client.model, limit=limit
    )
