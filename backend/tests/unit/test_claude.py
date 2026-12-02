"""Testes do cliente do Claude com um servidor simulado, sem usar a rede."""

import json
import logging
from collections.abc import Callable
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import SecretStr

from app.clients.answers import AnswerPart, Citation, SourceDocument
from app.clients.claude import MAX_TOKENS, ClaudeAnswerClient, open_claude_client
from app.core.errors import (
    AnswerError,
    AnswerNotConfiguredError,
    AnswerRefusedError,
    AnswerResponseError,
    AnswerTooLongError,
    AnswerUnavailableError,
)

Handler = Callable[[httpx2.Request], httpx2.Response]

SOURCES = [
    SourceDocument(title="aula.pdf, página 3", blocks=["conteudo-secreto-a", "Bloco 2"]),
    SourceDocument(title="aula.pdf, página 7", blocks=["Bloco único"]),
]


def make_client(handler: Handler) -> ClaudeAnswerClient:
    sdk_client = anthropic.Anthropic(
        api_key="chave-de-teste",
        base_url="https://claude.test",
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
        # Sem novas tentativas, para os testes de erro não esperarem
        max_retries=0,
    )
    return ClaudeAnswerClient(sdk_client, model="modelo-teste", effort="low")


def message(
    content: list[dict[str, Any]],
    stop_reason: str = "end_turn",
    stop_details: dict[str, Any] | None = None,
) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_teste",
            "type": "message",
            "role": "assistant",
            "model": "modelo-teste",
            "content": content,
            "stop_reason": stop_reason,
            "stop_details": stop_details,
            "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5},
        },
    )


def text(value: str, *citations: dict[str, Any]) -> dict[str, Any]:
    return {"type": "text", "text": value, "citations": list(citations) or None}


def cite(index: int, start: int, end: int) -> dict[str, Any]:
    return {
        "type": "search_result_location",
        "cited_text": "texto citado",
        "source": f"trecho-{index + 1}",
        "title": "título",
        "search_result_index": index,
        "start_block_index": start,
        "end_block_index": end,
    }


def test_sends_sources_as_search_results_before_question() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return message([text("Resposta")])

    make_client(handler).answer("O que é um AFD?", SOURCES)

    assert len(requests) == 1
    assert requests[0].url.path == "/v1/messages"
    body = json.loads(requests[0].content)
    assert body["model"] == "modelo-teste"
    assert body["max_tokens"] == MAX_TOKENS
    assert body["output_config"] == {"effort": "low"}
    assert "Responda com base apenas nesses trechos" in body["system"]
    # Sem thinking, o modelo usa o raciocínio adaptativo, que é o padrão
    assert "thinking" not in body
    [user_message] = body["messages"]
    assert user_message["role"] == "user"
    assert user_message["content"] == [
        {
            "type": "search_result",
            "source": "trecho-1",
            "title": "aula.pdf, página 3",
            "content": [
                {"type": "text", "text": "conteudo-secreto-a"},
                {"type": "text", "text": "Bloco 2"},
            ],
            "citations": {"enabled": True},
        },
        {
            "type": "search_result",
            "source": "trecho-2",
            "title": "aula.pdf, página 7",
            "content": [{"type": "text", "text": "Bloco único"}],
            "citations": {"enabled": True},
        },
        {"type": "text", "text": "O que é um AFD?"},
    ]


def test_returns_text_parts_with_search_result_citations() -> None:
    web_citation = {
        "type": "web_search_result_location",
        "cited_text": "x",
        "url": "https://exemplo.com",
        "title": "x",
        "encrypted_index": "x",
    }
    response = message(
        [
            {"type": "thinking", "thinking": "", "signature": "assinatura"},
            text("Um AFD ", cite(0, 0, 2)),
            text("tem estados.", cite(1, 0, 1), web_citation),
            text(" Sem fonte."),
        ]
    )

    parts = make_client(lambda _request: response).answer("pergunta", SOURCES)

    assert parts == [
        AnswerPart(text="Um AFD ", citations=[Citation(0, 0, 2)]),
        AnswerPart(text="tem estados.", citations=[Citation(1, 0, 1)]),
        AnswerPart(text=" Sem fonte.", citations=[]),
    ]


@pytest.mark.parametrize(
    ("stop_reason", "expected_error"),
    [
        ("max_tokens", AnswerTooLongError),
        ("tool_use", AnswerResponseError),
        ("model_context_window_exceeded", AnswerResponseError),
    ],
)
def test_rejects_interrupted_answer(stop_reason: str, expected_error: type[AnswerError]) -> None:
    client = make_client(lambda _request: message([text("Metade")], stop_reason))

    with pytest.raises(expected_error):
        client.answer("pergunta", SOURCES)


def test_refusal_is_logged_with_category_only(caplog: pytest.LogCaptureFixture) -> None:
    details = {"type": "refusal", "category": "cyber", "explanation": "explicacao-interna"}
    client = make_client(lambda _request: message([], "refusal", details))

    with caplog.at_level(logging.WARNING), pytest.raises(AnswerRefusedError):
        client.answer("pergunta", SOURCES)
    assert "cyber" in caplog.text
    assert "explicacao-interna" not in caplog.text


def test_rejects_answer_without_text() -> None:
    client = make_client(lambda _request: message([text("  ")]))

    with pytest.raises(AnswerResponseError):
        client.answer("pergunta", SOURCES)


@pytest.mark.parametrize(
    ("status_code", "expected_error"),
    [
        (400, AnswerResponseError),
        (401, AnswerNotConfiguredError),
        (402, AnswerNotConfiguredError),
        (403, AnswerNotConfiguredError),
        (404, AnswerNotConfiguredError),
        (429, AnswerUnavailableError),
        (500, AnswerUnavailableError),
        (502, AnswerUnavailableError),
        (503, AnswerUnavailableError),
        (504, AnswerUnavailableError),
        (529, AnswerUnavailableError),
    ],
)
def test_maps_http_errors_without_logging_their_messages(
    status_code: int, expected_error: type[AnswerError], caplog: pytest.LogCaptureFixture
) -> None:
    body = {"type": "error", "error": {"type": "erro", "message": "conteudo-secreto-a"}}
    client = make_client(lambda _request: httpx2.Response(status_code, json=body))

    with caplog.at_level(logging.DEBUG, logger="app"), pytest.raises(expected_error) as error:
        client.answer("pergunta", SOURCES)
    assert f"HTTP {status_code}" in caplog.text
    assert "conteudo-secreto-a" not in caplog.text + str(error.value)


def test_connection_failure_is_unavailable() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("sem rede", request=request)

    with pytest.raises(AnswerUnavailableError):
        make_client(handler).answer("pergunta", SOURCES)


@pytest.mark.parametrize("api_key", ["", "   "])
def test_missing_key_is_rejected_before_any_request(api_key: str) -> None:
    with (
        pytest.raises(AnswerNotConfiguredError),
        open_claude_client(api_key=SecretStr(api_key), model="modelo-teste", effort="low"),
    ):
        pass
