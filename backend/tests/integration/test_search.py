"""Testes da busca vetorial com o Postgres real e embeddings falsos."""

from collections.abc import Sequence

import pytest
from sqlalchemy.orm import Session

from app.core.errors import EmptyQuestionError, QuestionError, QuestionTooLongError
from app.db.models import EMBEDDING_DIMENSIONS, Chunk, Document, Page
from app.services.search import MAX_QUESTION_CHARS, TOP_K, search_chunks

pytestmark = pytest.mark.integration

MODEL = "modelo-falso"


def vector(x: float, y: float) -> list[float]:
    """Completa com zeros um vetor de duas dimensões, fácil de conferir."""
    return [x, y] + [0.0] * (EMBEDDING_DIMENSIONS - 2)


class FakeEmbeddingClient:
    """Toda pergunta recebe o vetor (1, 0)."""

    model = MODEL

    def __init__(self, session: Session) -> None:
        self._session = session
        self.questions: list[str] = []
        self.had_open_transaction = False

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        raise AssertionError("a busca deveria usar embed_query")

    def embed_query(self, text: str) -> list[float]:
        self.questions.append(text)
        self.had_open_transaction = self._session.in_transaction()
        return vector(1, 0)


@pytest.fixture
def embedding_client(db_session: Session) -> FakeEmbeddingClient:
    return FakeEmbeddingClient(db_session)


def save_document(
    session: Session,
    filename: str,
    chunks_by_page: dict[int, list[tuple[str, list[float]]]],
    *,
    model: str = MODEL,
) -> None:
    pages = [
        Page(
            page_number=number,
            text="Texto da página",
            chunks=[
                Chunk(chunk_index=index, content=content, embedding=embedding)
                for index, (content, embedding) in enumerate(chunks)
            ],
        )
        for number, chunks in chunks_by_page.items()
    ]
    session.add(
        Document(
            filename=filename,
            # O nome serve de hash: só precisa ser diferente em cada documento
            sha256=filename,
            page_count=max(chunks_by_page),
            embedding_model=model,
            pages=pages,
        )
    )
    session.commit()


def test_orders_by_cosine_and_returns_each_source(
    db_session: Session, embedding_client: FakeEmbeddingClient
) -> None:
    # A ordem seria C, A, B pela distância euclidiana e B, A, C pelo produto interno
    save_document(
        db_session,
        "grafos.pdf",
        {2: [("C", vector(0.5, 1))], 7: [("oposto", vector(-1, 0)), ("A", vector(3, 0))]},
    )
    save_document(db_session, "arvores.pdf", {4: [("B", vector(5, 5))]})

    results = search_chunks(db_session, embedding_client, "pergunta")

    assert [(chunk.content, chunk.filename, chunk.page_number) for chunk in results] == [
        ("A", "grafos.pdf", 7),
        ("B", "arvores.pdf", 4),
        ("C", "grafos.pdf", 2),
        ("oposto", "grafos.pdf", 7),
    ]
    assert [chunk.similarity for chunk in results] == pytest.approx(
        [1, 0.7071, 0.4472, -1], abs=1e-4
    )
    assert len({chunk.chunk_id for chunk in results}) == 4


def test_ignores_chunks_from_other_embedding_models(
    db_session: Session, embedding_client: FakeEmbeddingClient
) -> None:
    save_document(db_session, "atual.pdf", {1: [("atual", vector(0, 1))]})
    save_document(db_session, "antigo.pdf", {1: [("antigo", vector(1, 0))]}, model="outro-modelo")

    results = search_chunks(db_session, embedding_client, "pergunta")

    assert [chunk.content for chunk in results] == ["atual"]


def test_limits_results(db_session: Session, embedding_client: FakeEmbeddingClient) -> None:
    chunks = [(str(y), vector(1, y)) for y in range(TOP_K + 2)]
    save_document(db_session, "aula.pdf", {1: chunks[::-1]})

    default_results = search_chunks(db_session, embedding_client, "pergunta")
    short_results = search_chunks(db_session, embedding_client, "pergunta", limit=2)

    assert [chunk.content for chunk in default_results] == [str(y) for y in range(TOP_K)]
    assert [chunk.content for chunk in short_results] == ["0", "1"]


def test_returns_nothing_when_there_are_no_documents(
    db_session: Session, embedding_client: FakeEmbeddingClient
) -> None:
    assert search_chunks(db_session, embedding_client, "pergunta") == []


def test_embeds_trimmed_question_without_open_transaction(
    db_session: Session, embedding_client: FakeEmbeddingClient
) -> None:
    question = "x" * MAX_QUESTION_CHARS

    search_chunks(db_session, embedding_client, f"  {question}\n")

    assert embedding_client.questions == [question]
    assert embedding_client.had_open_transaction is False


@pytest.mark.parametrize(
    ("question", "expected_error"),
    [
        pytest.param("", EmptyQuestionError, id="vazia"),
        pytest.param(" \n", EmptyQuestionError, id="so-espacos"),
        pytest.param("x" * (MAX_QUESTION_CHARS + 1), QuestionTooLongError, id="longa"),
    ],
)
def test_rejects_invalid_question_before_generating_embedding(
    db_session: Session,
    embedding_client: FakeEmbeddingClient,
    question: str,
    expected_error: type[QuestionError],
) -> None:
    with pytest.raises(expected_error):
        search_chunks(db_session, embedding_client, question)
    assert embedding_client.questions == []
