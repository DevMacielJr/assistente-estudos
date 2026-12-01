"""Testes do envio de PDFs com o Postgres real e embeddings falsos."""

from collections.abc import Iterator, Sequence

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import Settings
from app.core.errors import (
    EmbeddingError,
    EmbeddingNotConfiguredError,
    EmbeddingResponseError,
    EmbeddingUnavailableError,
)
from app.db.models import EMBEDDING_DIMENSIONS, Chunk, Document, Page
from app.db.session import get_session
from app.main import create_app
from app.repositories import documents
from app.services import ingestion
from tests.pdf_factory import make_pdf

pytestmark = pytest.mark.integration


class FakeEmbeddingClient:
    """Gera vetores previsíveis: o primeiro valor é a posição do texto."""

    model = "modelo-falso"

    def __init__(self, session: Session) -> None:
        self._session = session
        self.calls: list[list[str]] = []
        self.error: EmbeddingError | None = None
        self.had_open_transaction = False

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        self.had_open_transaction = self._session.in_transaction()
        if self.error is not None:
            raise self.error
        return [
            [float(position)] + [0.5] * (EMBEDDING_DIMENSIONS - 1) for position in range(len(texts))
        ]

    def embed_query(self, text: str) -> list[float]:
        raise AssertionError("o envio de PDFs não deveria gerar o embedding de uma pergunta")


@pytest.fixture
def embedding_client(db_session: Session) -> FakeEmbeddingClient:
    return FakeEmbeddingClient(db_session)


@pytest.fixture
def client(db_session: Session, embedding_client: FakeEmbeddingClient) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[deps.get_embedding_client] = lambda: embedding_client
    with TestClient(app) as test_client:
        yield test_client


def upload(client: TestClient, data: bytes, filename: str = "aula.pdf") -> Response:
    return client.post("/api/documents", files={"file": (filename, data, "application/pdf")})


def count_documents(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Document)) or 0


def test_upload_saves_pages_and_matches_each_chunk_to_its_embedding(
    client: TestClient, db_session: Session, embedding_client: FakeEmbeddingClient
) -> None:
    long_text = "Uma frase sobre autômatos. " * 80
    response = upload(client, make_pdf("Primeira", "", long_text), "aula 5 - árvores.pdf")

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "aula 5 - árvores.pdf"
    assert body["page_count"] == 3
    assert body["pages_without_text"] == [2]
    assert body["chunk_count"] == 3
    assert body["created_at"]

    db_session.expunge_all()
    document = db_session.scalars(select(Document)).one()
    assert str(document.id) == body["id"]
    assert document.embedding_model == "modelo-falso"
    assert [(page.page_number, len(page.chunks)) for page in document.pages] == [
        (1, 1),
        (2, 0),
        (3, 2),
    ]

    chunks = db_session.scalars(
        select(Chunk).join(Page).order_by(Page.page_number, Chunk.chunk_index)
    ).all()
    assert [chunk.content for chunk in chunks] == embedding_client.calls[0]
    assert [chunk.embedding[0] for chunk in chunks] == [0, 1, 2]


def test_no_transaction_is_open_while_generating_embeddings(
    client: TestClient, embedding_client: FakeEmbeddingClient
) -> None:
    assert upload(client, make_pdf("Texto")).status_code == 201
    assert embedding_client.had_open_transaction is False


def test_duplicate_is_rejected_without_generating_embeddings_again(
    client: TestClient, db_session: Session, embedding_client: FakeEmbeddingClient
) -> None:
    data = make_pdf("Texto")
    assert upload(client, data, "original.pdf").status_code == 201

    response = upload(client, data, "outro-nome.pdf")

    assert response.status_code == 409
    assert response.json() == {"detail": "Este arquivo já foi enviado."}
    assert len(embedding_client.calls) == 1
    assert count_documents(db_session) == 1


def test_database_rejects_duplicate_when_initial_check_misses_it(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = make_pdf("Texto")
    assert upload(client, data).status_code == 201
    # Simula dois envios simultâneos: ambos passam pela verificação inicial
    monkeypatch.setattr(documents, "exists_by_sha256", lambda _session, _sha256: False)

    assert upload(client, data).status_code == 409
    assert count_documents(db_session) == 1


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (EmbeddingResponseError(), 502),
        (EmbeddingNotConfiguredError(), 503),
        (EmbeddingUnavailableError(), 503),
    ],
)
def test_nothing_is_saved_when_embeddings_fail(
    client: TestClient,
    db_session: Session,
    embedding_client: FakeEmbeddingClient,
    error: EmbeddingError,
    status_code: int,
) -> None:
    embedding_client.error = error

    response = upload(client, make_pdf("Texto"))

    assert response.status_code == status_code
    assert response.json() == {"detail": str(error)}
    for model in (Document, Page, Chunk):
        assert db_session.scalar(select(func.count()).select_from(model)) == 0


@pytest.mark.parametrize(
    ("data", "status_code"),
    [
        pytest.param(b"", 415, id="vazio"),
        pytest.param(b"texto comum", 415, id="nao-e-pdf"),
        pytest.param(b"%PDF-1.7 incompleto", 422, id="corrompido"),
        pytest.param(make_pdf("Texto", password="senha"), 422, id="com-senha"),
        pytest.param(make_pdf(""), 422, id="sem-texto"),
    ],
)
def test_rejects_invalid_file_before_generating_embeddings(
    client: TestClient,
    embedding_client: FakeEmbeddingClient,
    data: bytes,
    status_code: int,
) -> None:
    response = upload(client, data)

    assert response.status_code == status_code
    assert isinstance(response.json()["detail"], str)
    assert embedding_client.calls == []


def test_accepts_file_at_size_limit_and_rejects_larger_one(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = make_pdf("Texto")

    monkeypatch.setattr(ingestion, "MAX_FILE_BYTES", len(data) - 1)
    assert upload(client, data).status_code == 413

    monkeypatch.setattr(ingestion, "MAX_FILE_BYTES", len(data))
    assert upload(client, data).status_code == 201


def test_rejects_pdf_with_too_many_pages(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ingestion, "MAX_PAGES", 1)

    response = upload(client, make_pdf("Um", "Dois"))

    assert response.status_code == 422
    assert "2 páginas" in response.json()["detail"]


def test_request_without_file_is_rejected(client: TestClient) -> None:
    assert client.post("/api/documents").status_code == 422


def test_missing_api_key_returns_clear_error(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(voyage_api_key=SecretStr(""))
    monkeypatch.setattr(deps, "get_settings", lambda: settings)
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session

    with TestClient(app) as client:
        response = upload(client, make_pdf("Texto"))

    assert response.status_code == 503
    assert "VOYAGE_API_KEY" in response.json()["detail"]
