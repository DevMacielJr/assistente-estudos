"""Testes do cliente do Ollama com um servidor simulado, sem usar a rede."""

import json
import logging
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from app.clients.answers import NO_ANSWER_MARKER, AnswerPart, Citation, SourceDocument
from app.clients.ollama import NUM_CTX, NUM_PREDICT, OllamaAnswerClient, parse_cited_text
from app.core.errors import (
    AnswerError,
    AnswerNotConfiguredError,
    AnswerResponseError,
    AnswerTooLongError,
    AnswerUnavailableError,
)

Handler = Callable[[httpx2.Request], httpx2.Response]

SOURCES = [
    SourceDocument(title="aula.pdf, página 23", blocks=["Bloco A", "Bloco B"]),
    SourceDocument(title="aula.pdf, página 7", blocks=["Bloco C"]),
]
WHOLE_FIRST = Citation(0, 0, 2)
WHOLE_SECOND = Citation(1, 0, 1)


def make_client(handler: Handler) -> OllamaAnswerClient:
    http_client = httpx2.Client(
        base_url="http://ollama.test:11434", transport=httpx2.MockTransport(handler)
    )
    return OllamaAnswerClient(http_client, model="modelo-local")


def chat(content: str, done_reason: str | None = "stop", **extra: Any) -> httpx2.Response:
    body = {
        "model": "modelo-local",
        "message": {"role": "assistant", "content": content},
        "done": True,
        "done_reason": done_reason,
        "prompt_eval_count": 100,
        "eval_count": 20,
        **extra,
    }
    return httpx2.Response(200, json=body)


def test_sends_numbered_excerpts_without_file_or_page() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return chat("Resposta [1].")

    make_client(handler).answer("O que é um AFD?", SOURCES)

    assert len(requests) == 1
    assert str(requests[0].url) == "http://ollama.test:11434/api/chat"
    body = json.loads(requests[0].content)
    assert body["model"] == "modelo-local"
    assert body["stream"] is False
    assert body["think"] is False
    assert body["options"] == {"num_ctx": NUM_CTX, "num_predict": NUM_PREDICT}
    system, user = body["messages"]
    assert system["role"] == "system"
    assert NO_ANSWER_MARKER in system["content"]
    assert "[2, 3]" in system["content"]
    assert user == {
        "role": "user",
        "content": (
            "Trechos do material:\n\n[1]\nBloco A\nBloco B\n\n[2]\nBloco C\n\n"
            "Pergunta: O que é um AFD?"
        ),
    }
    # O modelo não recebe o nome do arquivo nem a página
    assert "aula.pdf" not in user["content"]
    assert "página" not in user["content"]


def test_returns_parts_with_citations_to_whole_excerpts() -> None:
    client = make_client(lambda _request: chat("Um AFD tem estados [1]. Ele lê símbolos [2]."))

    assert client.answer("pergunta", SOURCES) == [
        AnswerPart(text="Um AFD tem estados.", citations=[WHOLE_FIRST]),
        AnswerPart(text=" Ele lê símbolos.", citations=[WHOLE_SECOND]),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "Frase [1, 2] fim",
            [
                AnswerPart("Frase", [WHOLE_FIRST, WHOLE_SECOND]),
                AnswerPart(" fim", []),
            ],
            id="varios-numeros",
        ),
        pytest.param(
            "Frase [1][2][1].",
            [AnswerPart("Frase.", [WHOLE_FIRST, WHOLE_SECOND])],
            id="citacoes-seguidas-e-repetidas",
        ),
        pytest.param(
            "Sem citação nenhuma.",
            [AnswerPart("Sem citação nenhuma.", [])],
            id="sem-citacao",
        ),
        pytest.param(
            "Frase [9]. Outra [1].",
            [AnswerPart("Frase.", []), AnswerPart(" Outra.", [WHOLE_FIRST])],
            id="numero-inexistente",
        ),
        pytest.param(
            "Frase [0, 2].",
            [AnswerPart("Frase.", [WHOLE_SECOND])],
            id="um-numero-valido-e-um-invalido",
        ),
        pytest.param(
            "[1] Começa com citação.",
            [AnswerPart("", [WHOLE_FIRST]), AnswerPart(" Começa com citação.", [])],
            id="citacao-no-inicio",
        ),
        pytest.param(
            "- item um [1]\n- item dois [2]",
            [
                AnswerPart("- item um", [WHOLE_FIRST]),
                AnswerPart("\n- item dois", [WHOLE_SECOND]),
            ],
            id="lista-mantem-quebras-de-linha",
        ),
    ],
)
def test_parse_cited_text(text: str, expected: list[AnswerPart]) -> None:
    assert parse_cited_text(text, SOURCES) == expected


def test_nonexistent_number_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        parse_cited_text("Frase [9].", SOURCES)

    assert "trecho 9" in caplog.text


@pytest.mark.parametrize(
    ("response", "expected_error"),
    [
        pytest.param(chat("Metade", "length"), AnswerTooLongError, id="cortada"),
        pytest.param(chat("Texto", "load"), AnswerResponseError, id="motivo-inesperado"),
        pytest.param(chat("Texto", None), AnswerResponseError, id="sem-motivo"),
        pytest.param(chat("   "), AnswerResponseError, id="vazia"),
        pytest.param(httpx2.Response(200, text="<html>"), AnswerResponseError, id="nao-e-json"),
        pytest.param(httpx2.Response(200, json={"done": True}), AnswerResponseError, id="sem-msg"),
    ],
)
def test_rejects_unusable_answer(
    response: httpx2.Response, expected_error: type[AnswerError]
) -> None:
    with pytest.raises(expected_error):
        make_client(lambda _request: response).answer("pergunta", SOURCES)


def test_warns_when_context_may_have_been_cut(caplog: pytest.LogCaptureFixture) -> None:
    response = chat("Texto [1].", prompt_eval_count=NUM_CTX, eval_count=1)

    with caplog.at_level(logging.WARNING):
        make_client(lambda _request: response).answer("pergunta", SOURCES)

    assert "contexto" in caplog.text


def test_missing_model_explains_how_to_download_it() -> None:
    response = httpx2.Response(404, json={"error": "model 'modelo-local' not found"})

    with pytest.raises(AnswerNotConfiguredError, match="ollama pull modelo-local"):
        make_client(lambda _request: response).answer("pergunta", SOURCES)


@pytest.mark.parametrize(
    ("status_code", "expected_error"),
    [(400, AnswerResponseError), (500, AnswerResponseError), (503, AnswerUnavailableError)],
)
def test_maps_other_http_errors(status_code: int, expected_error: type[AnswerError]) -> None:
    response = httpx2.Response(status_code, json={"error": "falhou"})

    with pytest.raises(expected_error):
        make_client(lambda _request: response).answer("pergunta", SOURCES)


def test_connection_failure_explains_what_to_check() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("recusada", request=request)

    with pytest.raises(AnswerUnavailableError, match="OLLAMA_BASE_URL"):
        make_client(handler).answer("pergunta", SOURCES)


def test_timeout_suggests_a_smaller_model() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("demorou", request=request)

    with pytest.raises(AnswerUnavailableError, match="OLLAMA_MODEL"):
        make_client(handler).answer("pergunta", SOURCES)
