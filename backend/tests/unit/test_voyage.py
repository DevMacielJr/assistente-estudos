"""Testes do cliente do Voyage com um servidor simulado, sem usar a rede."""

import json
import logging
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from pydantic import SecretStr

from app.clients.voyage import BATCH_SIZE, VoyageEmbeddingClient, open_voyage_client
from app.core.errors import (
    EmbeddingError,
    EmbeddingNotConfiguredError,
    EmbeddingResponseError,
    EmbeddingUnavailableError,
)

DIMENSIONS = 2
Handler = Callable[[httpx2.Request], httpx2.Response]


def make_client(handler: Handler, waits: list[float] | None = None) -> VoyageEmbeddingClient:
    """Cria um cliente ligado ao servidor simulado. As esperas só são anotadas."""
    recorded_waits = waits if waits is not None else []
    http_client = httpx2.Client(
        base_url="https://voyage.test/v1", transport=httpx2.MockTransport(handler)
    )
    return VoyageEmbeddingClient(
        http_client,
        model="voyage-4",
        dimensions=DIMENSIONS,
        sleep=recorded_waits.append,
    )


def embed_by_length(request: httpx2.Request) -> httpx2.Response:
    """Responde em ordem inversa. O vetor traz o tamanho do texto."""
    texts = json.loads(request.content)["input"]
    data = [{"index": index, "embedding": [len(text), 0.5]} for index, text in enumerate(texts)]
    return httpx2.Response(200, json={"data": data[::-1]})


@pytest.mark.parametrize("input_type", ["document", "query"])
def test_sends_expected_request(input_type: str) -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return embed_by_length(request)

    client = make_client(handler)
    if input_type == "query":
        assert client.embed_query("texto") == [5, 0.5]
    else:
        assert client.embed_documents(["texto"]) == [[5, 0.5]]

    assert len(requests) == 1
    assert str(requests[0].url) == "https://voyage.test/v1/embeddings"
    assert json.loads(requests[0].content) == {
        "input": ["texto"],
        "model": "voyage-4",
        "input_type": input_type,
        "output_dimension": DIMENSIONS,
        "truncation": False,
    }


def test_restores_text_order_from_indexes() -> None:
    embeddings = make_client(embed_by_length).embed_documents(["a", "bb", "ccc"])

    assert embeddings == [[1, 0.5], [2, 0.5], [3, 0.5]]


def test_splits_texts_into_batches_and_keeps_order() -> None:
    batch_sizes: list[int] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        batch_sizes.append(len(json.loads(request.content)["input"]))
        return embed_by_length(request)

    texts = ["x" * size for size in range(1, BATCH_SIZE + 3)]
    embeddings = make_client(handler).embed_documents(texts)

    assert batch_sizes == [BATCH_SIZE, 2]
    assert [embedding[0] for embedding in embeddings] == [len(text) for text in texts]


def test_empty_list_makes_no_request() -> None:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("não deveria chamar a API")

    assert make_client(handler).embed_documents([]) == []


@pytest.mark.parametrize("status_code", [429, 500, 502, 503, 504])
def test_retries_temporary_http_failures(status_code: int) -> None:
    waits: list[float] = []
    failures = [status_code, status_code]

    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(failures.pop()) if failures else embed_by_length(request)

    assert make_client(handler, waits).embed_documents(["a"]) == [[1, 0.5]]
    assert waits == [1, 2]


def test_gives_up_after_repeated_timeouts() -> None:
    waits: list[float] = []
    attempts = 0

    def handler(request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        raise httpx2.ReadTimeout("demorou demais", request=request)

    with pytest.raises(EmbeddingUnavailableError):
        make_client(handler, waits).embed_documents(["a"])
    assert attempts == 4
    assert waits == [1, 2, 4]


@pytest.mark.parametrize(
    ("status_code", "expected_error"),
    [
        (400, EmbeddingResponseError),
        (401, EmbeddingNotConfiguredError),
        (403, EmbeddingNotConfiguredError),
    ],
)
def test_permanent_failure_is_not_retried_or_logged_in_full(
    status_code: int, expected_error: type[EmbeddingError], caplog: pytest.LogCaptureFixture
) -> None:
    attempts = 0

    def handler(_request: httpx2.Request) -> httpx2.Response:
        nonlocal attempts
        attempts += 1
        return httpx2.Response(status_code, json={"detail": "conteudo-do-pdf"})

    with caplog.at_level(logging.DEBUG), pytest.raises(expected_error) as error:
        make_client(handler).embed_documents(["a"])
    assert attempts == 1
    assert f"HTTP {status_code}" in caplog.text
    assert "conteudo-do-pdf" not in caplog.text + str(error.value)


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="sem-data"),
        pytest.param({"data": []}, id="vetor-faltando"),
        pytest.param({"data": [{"index": 1, "embedding": [1, 2]}]}, id="indice-errado"),
        pytest.param({"data": [{"index": 0, "embedding": [1, 2]}] * 2}, id="vetor-repetido"),
        pytest.param({"data": [{"index": 0, "embedding": [1]}]}, id="dimensao-errada"),
        pytest.param({"data": [{"index": 0, "embedding": ["x", 2]}]}, id="valor-invalido"),
    ],
)
def test_rejects_unexpected_response(body: dict[str, Any]) -> None:
    client = make_client(lambda _request: httpx2.Response(200, json=body))

    with pytest.raises(EmbeddingResponseError):
        client.embed_documents(["a"])


def test_rejects_response_that_is_not_json() -> None:
    client = make_client(lambda _request: httpx2.Response(200, text="<html>"))

    with pytest.raises(EmbeddingResponseError):
        client.embed_documents(["a"])


@pytest.mark.parametrize("api_key", ["", "   "])
def test_missing_key_is_rejected_before_any_request(api_key: str) -> None:
    with (
        pytest.raises(EmbeddingNotConfiguredError),
        open_voyage_client(
            api_key=SecretStr(api_key),
            base_url="https://voyage.test/v1",
            model="voyage-4",
            dimensions=DIMENSIONS,
        ),
    ):
        pass
