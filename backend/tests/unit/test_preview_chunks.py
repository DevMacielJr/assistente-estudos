"""Testes do comando que mostra os chunks."""

from pathlib import Path

import pytest

from app.cli.preview_chunks import main
from tests.pdf_factory import make_pdf


@pytest.fixture
def pdf_path(tmp_path: Path) -> Path:
    path = tmp_path / "aula.pdf"
    path.write_bytes(make_pdf("Primeira", "", "Terceira"))
    return path


def test_shows_summary_and_only_selected_page(
    pdf_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([str(pdf_path), "--page", "3"]) == 0

    output = capsys.readouterr().out
    assert "Páginas: 3" in output
    assert "Páginas sem texto: 2" in output
    assert "Chunks: 2" in output
    assert "Terceira" in output
    assert "Primeira" not in output


@pytest.mark.parametrize(
    "extra_args", [["--page", "0"], ["--page", "4"], ["--max-chars", "100", "--overlap", "50"]]
)
def test_reports_invalid_options(
    pdf_path: Path, capsys: pytest.CaptureFixture[str], extra_args: list[str]
) -> None:
    assert main([str(pdf_path), *extra_args]) == 1
    assert capsys.readouterr().err.startswith("Erro:")


def test_reports_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(tmp_path / "nao-existe.pdf")]) == 1
    assert capsys.readouterr().err.startswith("Erro:")
