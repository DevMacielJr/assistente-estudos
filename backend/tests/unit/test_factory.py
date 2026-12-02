"""Testes da escolha do provedor de respostas pelo .env."""

import pytest
from pydantic import SecretStr

from app.clients.claude import ClaudeAnswerClient
from app.clients.factory import open_answer_client
from app.clients.ollama import OllamaAnswerClient
from app.core.config import Settings
from app.core.errors import AnswerNotConfiguredError


def test_ollama_is_the_default_provider() -> None:
    settings = Settings(ollama_model="modelo-local")

    with open_answer_client(settings) as client:
        assert isinstance(client, OllamaAnswerClient)
        assert client.model == "modelo-local"


def test_anthropic_provider_uses_claude() -> None:
    settings = Settings(
        llm_provider="anthropic",
        anthropic_api_key=SecretStr("chave-de-teste"),
        anthropic_model="modelo-claude",
    )

    with open_answer_client(settings) as client:
        assert isinstance(client, ClaudeAnswerClient)
        assert client.model == "modelo-claude"


def test_anthropic_provider_without_key_explains_what_to_set() -> None:
    settings = Settings(llm_provider="anthropic", anthropic_api_key=SecretStr(""))

    with (
        pytest.raises(AnswerNotConfiguredError, match="ANTHROPIC_API_KEY"),
        open_answer_client(settings),
    ):
        pass
