"""Testes da extração e da limpeza do texto."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.errors import (
    InvalidPdfError,
    PasswordProtectedPdfError,
    PdfWithoutTextError,
    TooManyPagesError,
)
from app.services import pdf_extractor
from app.services.pdf_extractor import ExtractedPage, clean_text, extract_pages
from tests.pdf_factory import make_pdf

# Código que um PDF real de slides usou como marcador de lista
PRIVATE_USE_CHARACTER = chr(0xF06D)


def test_replaces_private_use_bullets_and_keeps_indentation() -> None:
    raw_text = f"{PRIVATE_USE_CHARACTER} Item\n  {PRIVATE_USE_CHARACTER} Subitem"

    assert clean_text(raw_text) == "• Item\n  • Subitem"


def test_keeps_private_use_characters_that_may_belong_to_formulas() -> None:
    text = f"a = {PRIVATE_USE_CHARACTER} x\n{PRIVATE_USE_CHARACTER}x"

    assert clean_text(text) == text


def test_extracts_text_by_page_and_keeps_empty_pages() -> None:
    pages = extract_pages(make_pdf("Árvores e rotação", "", "Função x²"))

    assert pages == [
        ExtractedPage(number=1, text="Árvores e rotação"),
        ExtractedPage(number=2, text=""),
        ExtractedPage(number=3, text="Função x²"),
    ]


def test_joins_word_hyphenated_across_lines_in_real_pdf() -> None:
    pages = extract_pages(make_pdf("O balancea-\nmento da árvore"))

    assert pages[0].text == "O balanceamento da árvore"


@pytest.mark.parametrize("data", [b"", b"isto nao e um PDF", make_pdf("Texto")[:200]])
def test_rejects_invalid_files(data: bytes) -> None:
    with pytest.raises(InvalidPdfError):
        extract_pages(data)


def test_rejects_password_protected_pdf() -> None:
    with pytest.raises(PasswordProtectedPdfError):
        extract_pages(make_pdf("Texto", password="senha"))


def test_rejects_pdf_without_text() -> None:
    with pytest.raises(PdfWithoutTextError):
        extract_pages(make_pdf("", ""))


def test_page_limit_accepts_exact_count_and_rejects_more() -> None:
    data = make_pdf("Um", "Dois")

    assert len(extract_pages(data, max_pages=2)) == 2
    with pytest.raises(TooManyPagesError, match="tem 2 páginas, e o limite é 1"):
        extract_pages(data, max_pages=1)


def test_only_one_thread_uses_pdfium_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    active = 0
    max_active = 0
    counter_lock = threading.Lock()

    def fake_read(data: bytes, max_pages: int | None) -> list[str]:
        nonlocal active, max_active
        with counter_lock:
            active += 1
            max_active = max(max_active, active)
        # Dá tempo para outra thread entrar, caso o lock não funcione
        time.sleep(0.02)
        with counter_lock:
            active -= 1
        return ["texto"]

    monkeypatch.setattr(pdf_extractor, "_read_raw_texts", fake_read)

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(extract_pages, [b""] * 4))

    assert len(results) == 4
    assert max_active == 1


@pytest.mark.parametrize(
    ("raw_text", "expected"),
    [
        pytest.param("a\r\nb\rc", "a\nb\nc", id="quebras-de-linha"),
        pytest.param("balancea\x02mento", "balanceamento", id="hifen-x02"),
        pytest.param("balancea\ufffe\r\nmento", "balanceamento", id="hifen-fffe-com-quebra"),
        pytest.param("guarda-chuva", "guarda-chuva", id="hifen-normal"),
        pytest.param("a\x00b\x07c", "abc", id="caracteres-de-controle"),
        pytest.param("ac\u0327a\u0303o", "ação", id="acentos-separados"),
        pytest.param("deﬁnição de ﬂuxo", "definição de fluxo", id="ligaduras"),
        pytest.param("x² + y₁", "x² + y₁", id="formulas"),
        pytest.param("if x:\n    return  1", "if x:\n    return  1", id="espacos-no-codigo"),
        pytest.param("a  \n\t\n \n\nb", "a\n\nb", id="linhas-em-branco"),
        pytest.param(" \n\t ", "", id="so-espacos"),
    ],
)
def test_clean_text(raw_text: str, expected: str) -> None:
    assert clean_text(raw_text) == expected
