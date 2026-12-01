"""Busca vetorial na tabela de chunks."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document, Page


@dataclass(frozen=True, slots=True)
class FoundChunk:
    """Chunk encontrado, com os dados necessários para citar a fonte."""

    chunk_id: int
    filename: str
    page_number: int
    content: str
    # Cosseno entre a pergunta e o chunk: quanto maior, mais parecidos. Serve
    # para ordenar os resultados, não indica a chance de a resposta estar certa.
    similarity: float


def find_similar(
    session: Session,
    embedding: Sequence[float],
    *,
    embedding_model: str,
    limit: int,
) -> list[FoundChunk]:
    """Retorna os chunks mais próximos, do mais parecido ao menos parecido.

    Sem índice vetorial, o Postgres compara a pergunta com todos os chunks do
    modelo, então o resultado é exato.
    """
    # <=> é a distância de cosseno do pgvector, igual a 1 - similaridade
    distance = Chunk.embedding.cosine_distance(embedding)
    statement = (
        # Os vetores ficam de fora, porque só são necessários dentro do banco
        select(Chunk.id, Document.filename, Page.page_number, Chunk.content, distance)
        .join(Chunk.page)
        .join(Page.document)
        # Vetores de modelos diferentes não devem ser comparados
        .where(Document.embedding_model == embedding_model)
        # Textos iguais têm a mesma distância. O id mantém a ordem estável.
        .order_by(distance, Chunk.id)
        .limit(limit)
    )
    return [
        FoundChunk(
            chunk_id=chunk_id,
            filename=filename,
            page_number=page_number,
            content=content,
            similarity=1 - chunk_distance,
        )
        for chunk_id, filename, page_number, content, chunk_distance in session.execute(statement)
    ]
