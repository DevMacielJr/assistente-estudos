"""Testes da rota de perguntas com o Postgres real e clientes falsos."""

from collections.abc import Iterator, Sequence

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.api import deps
from app.clients.answers import NO_ANSWER_MARKER, AnswerPart, Citation, SourceDocument
from app.core.config import Settings
from app.core.errors import (
    AnswerError,
    AnswerNotConfiguredError,
    AnswerRefusedError,
    AnswerResponseError,
    AnswerTooLongError,
    AnswerUnavailableError,
)
from app.db.models import EMBEDDING_DIMENSIONS, Chunk, Document, Page
from app.db.session import get_session
from app.main import create_app
from app.services.answering import NO_ANSWER_TEXT

pytestmark = pytest.mark.integration

MODEL = "modelo-falso"


def vector(x: float, y: float) -> list[float]:
    return [x, y] + [0.0] * (EMBEDDING_DIMENSIONS - 2)


class FakeEmbeddingClient:
    model = MODEL

    def __init__(self) -> None:
        self.questions: list[str] = []

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        raise AssertionError("a pergunta deveria usar embed_query")

    def embed_query(self, text: str) -> list[float]:
        self.questions.append(text)
        return vector(1, 0)


class FakeAnswerClient:
    """Devolve partes preparadas pelo teste e registra o que recebeu."""

    model = "claude-falso"

    def __init__(self, session: Session) -> None:
        self._session = session
        self.parts: list[AnswerPart] = [AnswerPart(text="Resposta.", citations=[])]
        self.error: AnswerError | None = None
        self.calls: list[tuple[str, list[SourceDocument]]] = []
        self.had_open_transaction = False

    def answer(self, question: str, sources: Sequence[SourceDocument]) -> list[AnswerPart]:
        self.calls.append((question, list(sources)))
        self.had_open_transaction = self._session.in_transaction()
        if self.error is not None:
            raise self.error
        return self.parts


@pytest.fixture
def embedding_client() -> FakeEmbeddingClient:
    return FakeEmbeddingClient()


@pytest.fixture
def answer_client(db_session: Session) -> FakeAnswerClient:
    return FakeAnswerClient(db_session)


@pytest.fixture
def client(
    db_session: Session, embedding_client: FakeEmbeddingClient, answer_client: FakeAnswerClient
) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[deps.get_embedding_client] = lambda: embedding_client
    app.dependency_overrides[deps.get_answer_client] = lambda: answer_client
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def saved_material(db_session: Session) -> None:
    """Dois chunks: o da página 7 é o mais parecido com a pergunta."""
    pages = [
        Page(
            page_number=7,
            text="Definição",
            chunks=[
                Chunk(
                    chunk_index=0,
                    content="Definição de AFD\n\nUm AFD tem estados finitos.",
                    embedding=vector(1, 0),
                )
            ],
        ),
        Page(
            page_number=2,
            text="Exemplo",
            chunks=[Chunk(chunk_index=0, content="Exemplo: M1", embedding=vector(1, 1))],
        ),
    ]
    db_session.add(
        Document(
            filename="aula.pdf",
            sha256="a" * 64,
            page_count=7,
            embedding_model=MODEL,
            pages=pages,
        )
    )
    db_session.commit()


def ask(client: TestClient, question: str = "O que é um AFD?") -> dict[str, object]:
    response = client.post("/api/questions", json={"question": question})
    return {"status": response.status_code, "body": response.json()}


@pytest.mark.usefixtures("saved_material")
def test_answer_cites_page_and_excerpt_from_database(
    client: TestClient, answer_client: FakeAnswerClient
) -> None:
    # A mesma posição citada de novo, até na mesma parte, reusa o número da fonte
    repeated = Citation(0, 1, 2)
    answer_client.parts = [
        AnswerPart(text="Um AFD", citations=[repeated]),
        AnswerPart(text=" tem estados", citations=[repeated, Citation(1, 0, 1), repeated]),
        AnswerPart(text=" finitos", citations=[Citation(0, 0, 1)]),
        AnswerPart(text=" e mais.", citations=[]),
    ]

    result = ask(client)

    assert result["status"] == 200
    assert result["body"] == {
        "found_in_material": True,
        "segments": [
            {"text": "Um AFD", "source_ids": [1]},
            {"text": " tem estados", "source_ids": [1, 2]},
            {"text": " finitos", "source_ids": [3]},
            {"text": " e mais.", "source_ids": []},
        ],
        "sources": [
            {
                "id": 1,
                "filename": "aula.pdf",
                "page": 7,
                "excerpt": "Um AFD tem estados finitos.",
            },
            {"id": 2, "filename": "aula.pdf", "page": 2, "excerpt": "Exemplo: M1"},
            # Só o primeiro bloco: o fim do intervalo não entra no trecho
            {"id": 3, "filename": "aula.pdf", "page": 7, "excerpt": "Definição de AFD"},
        ],
    }


@pytest.mark.usefixtures("saved_material")
def test_sends_chunks_in_search_order_split_into_blocks(
    client: TestClient, embedding_client: FakeEmbeddingClient, answer_client: FakeAnswerClient
) -> None:
    ask(client, "  O que é um AFD?\n")

    assert embedding_client.questions == ["O que é um AFD?"]
    [(question, sources)] = answer_client.calls
    assert question == "O que é um AFD?"
    assert sources == [
        SourceDocument(
            title="aula.pdf, página 7",
            blocks=["Definição de AFD", "Um AFD tem estados finitos."],
        ),
        SourceDocument(title="aula.pdf, página 2", blocks=["Exemplo: M1"]),
    ]
    assert answer_client.had_open_transaction is False


@pytest.mark.usefixtures("saved_material")
@pytest.mark.parametrize(
    "citation",
    [
        pytest.param(Citation(2, 0, 1), id="fonte-inexistente"),
        pytest.param(Citation(-1, 0, 1), id="fonte-negativa"),
        pytest.param(Citation(0, 1, 3), id="bloco-alem-do-fim"),
        pytest.param(Citation(0, 1, 1), id="intervalo-vazio"),
    ],
)
def test_ignores_citation_to_nonexistent_position(
    client: TestClient, answer_client: FakeAnswerClient, citation: Citation
) -> None:
    answer_client.parts = [AnswerPart(text="Texto", citations=[citation])]

    result = ask(client)

    assert result["body"] == {
        "found_in_material": False,
        "segments": [{"text": "Texto", "source_ids": []}],
        "sources": [],
    }


@pytest.mark.usefixtures("saved_material")
@pytest.mark.parametrize(
    "parts",
    [
        pytest.param([AnswerPart(NO_ANSWER_MARKER, [])], id="so-o-marcador"),
        pytest.param(
            [AnswerPart("Talvez seja isso", [Citation(0, 0, 1)]), AnswerPart(NO_ANSWER_MARKER, [])],
            id="marcador-com-texto-citado",
        ),
    ],
)
def test_marker_means_the_material_does_not_answer(
    client: TestClient, answer_client: FakeAnswerClient, parts: list[AnswerPart]
) -> None:
    answer_client.parts = parts

    result = ask(client)

    assert result["status"] == 200
    assert result["body"] == {
        "found_in_material": False,
        "segments": [{"text": NO_ANSWER_TEXT, "source_ids": []}],
        "sources": [],
    }


@pytest.mark.usefixtures("saved_material")
def test_answer_without_any_citation_is_not_found_in_material(
    client: TestClient, answer_client: FakeAnswerClient
) -> None:
    answer_client.parts = [AnswerPart("Resposta de conhecimento geral.", [])]

    result = ask(client)

    assert result["body"] == {
        "found_in_material": False,
        "segments": [{"text": "Resposta de conhecimento geral.", "source_ids": []}],
        "sources": [],
    }


def test_without_material_the_model_is_not_called(
    client: TestClient, answer_client: FakeAnswerClient
) -> None:
    result = ask(client)

    assert result["status"] == 409
    assert "Envie um PDF" in str(result["body"])
    assert answer_client.calls == []


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
def test_invalid_question_calls_no_service(
    client: TestClient,
    embedding_client: FakeEmbeddingClient,
    answer_client: FakeAnswerClient,
    question: str,
) -> None:
    assert ask(client, question)["status"] == 422
    assert embedding_client.questions == []
    assert answer_client.calls == []


def test_request_without_question_is_rejected(client: TestClient) -> None:
    assert client.post("/api/questions", json={}).status_code == 422


@pytest.mark.usefixtures("saved_material")
@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (AnswerRefusedError(), 422),
        (AnswerTooLongError(), 502),
        (AnswerResponseError(), 502),
        (AnswerNotConfiguredError(), 503),
        (AnswerUnavailableError(), 503),
    ],
)
def test_answer_errors_have_clear_messages(
    client: TestClient, answer_client: FakeAnswerClient, error: AnswerError, status_code: int
) -> None:
    answer_client.error = error

    result = ask(client)

    assert result["status"] == status_code
    assert result["body"] == {"detail": str(error)}


def test_missing_anthropic_key_returns_clear_error_before_any_request(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A chave do Voyage é falsa: a rota deve falhar antes de chamar o Voyage
    settings = Settings(
        voyage_api_key=SecretStr("chave-falsa"),
        voyage_base_url="https://voyage.invalid/v1",
        llm_provider="anthropic",
        anthropic_api_key=SecretStr(""),
    )
    monkeypatch.setattr(deps, "get_settings", lambda: settings)
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session

    with TestClient(app) as client:
        result = ask(client)

    assert result["status"] == 503
    assert "ANTHROPIC_API_KEY" in str(result["body"])


@pytest.mark.usefixtures("saved_material")
def test_ollama_offline_returns_clear_error(
    db_session: Session, embedding_client: FakeEmbeddingClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Usa o cliente real do Ollama, apontando para um endereço que não existe
    settings = Settings(llm_provider="ollama", ollama_base_url="http://ollama.invalid:11434")
    monkeypatch.setattr(deps, "get_settings", lambda: settings)
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[deps.get_embedding_client] = lambda: embedding_client

    with TestClient(app) as client:
        result = ask(client)

    assert result["status"] == 503
    assert "Ollama" in str(result["body"])
