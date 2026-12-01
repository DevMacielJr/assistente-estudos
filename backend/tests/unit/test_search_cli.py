"""Testes do comando de busca, sem usar o banco nem o Voyage."""

import pytest
from pydantic import SecretStr

from app.cli import search
from app.core.config import Settings
from app.repositories.chunks import FoundChunk


def test_prints_source_similarity_and_content(capsys: pytest.CaptureFixture[str]) -> None:
    chunk = FoundChunk(
        chunk_id=1, filename="aula.pdf", page_number=23, content="Definição", similarity=0.71239
    )

    search.print_results([chunk])

    output = capsys.readouterr().out
    assert "1. aula.pdf, página 23 (similaridade 0.712)" in output
    assert "Definição" in output


def test_explains_empty_result(capsys: pytest.CaptureFixture[str]) -> None:
    search.print_results([])

    assert "Envie um PDF" in capsys.readouterr().out


@pytest.mark.parametrize("limit", ["0", "-1", "abc"])
def test_rejects_invalid_limit(limit: str) -> None:
    with pytest.raises(SystemExit) as error:
        search.main(["pergunta", "--limit", limit])
    assert error.value.code == 2


def test_missing_api_key_returns_clear_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = Settings(voyage_api_key=SecretStr(""))
    monkeypatch.setattr(search, "get_settings", lambda: settings)

    assert search.main(["pergunta"]) == 1
    assert "VOYAGE_API_KEY" in capsys.readouterr().err
