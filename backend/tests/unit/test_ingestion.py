"""Testes das funções de ingestão que não usam o banco."""

import pytest

from app.services.ingestion import normalize_filename


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        pytest.param("aula 5 - árvores.pdf", "aula 5 - árvores.pdf", id="nome-comum"),
        pytest.param("../../etc/aula.pdf", "aula.pdf", id="caminho-linux"),
        pytest.param(r"C:\Users\aluno\aula.pdf", "aula.pdf", id="caminho-windows"),
        pytest.param("au\x00la\n.pdf", "aula.pdf", id="caracteres-de-controle"),
        pytest.param(None, "documento.pdf", id="sem-nome"),
        pytest.param("  ", "documento.pdf", id="so-espacos"),
        pytest.param("pasta/", "documento.pdf", id="so-pasta"),
        pytest.param("a" * 300, "a" * 255, id="nome-longo"),
    ],
)
def test_normalize_filename(filename: str | None, expected: str) -> None:
    assert normalize_filename(filename) == expected
