"""Testes da divisão em chunks."""

import random

import pytest

from app.services.chunker import (
    DEFAULT_MAX_CHARS,
    DEFAULT_OVERLAP_CHARS,
    TextChunk,
    chunk_pages,
    split_text,
)
from app.services.pdf_extractor import ExtractedPage


@pytest.mark.parametrize("text", ["", "  \n\t "])
def test_blank_text_has_no_chunks(text: str) -> None:
    assert split_text(text) == []


def test_text_at_the_limit_stays_in_one_chunk() -> None:
    text = "a" * DEFAULT_MAX_CHARS

    assert split_text(text) == [text]


def test_text_over_the_limit_is_split() -> None:
    assert len(split_text("a" * (DEFAULT_MAX_CHARS + 1))) == 2


@pytest.mark.parametrize(
    ("text", "first_chunk"),
    [
        # Em cada caso, também há um corte pior mais perto do limite
        pytest.param("aaaa bbbb ccc\n\ndd. ee ffff gggg", "aaaa bbbb ccc", id="paragrafo"),
        pytest.param("aaaa bbbb cc. dd\nee ffff gggg", "aaaa bbbb cc.", id="frase"),
        pytest.param('aaaa bbbb c." dd\nee ffff gggg', 'aaaa bbbb c."', id="frase-com-aspas"),
        pytest.param("aaaa bbbb ccc\ndd ee ffff gggg", "aaaa bbbb ccc", id="linha"),
        pytest.param("aaaa bbbb cccc dddddddd eeee", "aaaa bbbb cccc", id="palavra"),
        pytest.param("a" * 30, "a" * 20, id="sem-espacos"),
    ],
)
def test_uses_best_available_cut(text: str, first_chunk: str) -> None:
    assert split_text(text, max_chars=20, overlap_chars=0)[0] == first_chunk


def test_can_cut_exactly_at_the_limit() -> None:
    chunks = split_text("aaaa bbbbb cccc", max_chars=10, overlap_chars=0)

    assert chunks == ["aaaa bbbbb", "cccc"]


def test_decimal_number_is_not_treated_as_end_of_sentence() -> None:
    chunks = split_text("valor de pi 3.14159 aproximado", max_chars=20, overlap_chars=0)

    assert chunks[0] == "valor de pi 3.14159"


def test_ignores_good_cut_that_would_create_a_tiny_chunk() -> None:
    chunks = split_text("Oi.\n\naaaa bbbb cccc dddd eeee", max_chars=20, overlap_chars=0)

    assert chunks[0] == "Oi.\n\naaaa bbbb cccc"


def test_overlap_repeats_whole_words() -> None:
    chunks = split_text("aaaa bbbb cccc dddd eeee", max_chars=14, overlap_chars=6)

    assert chunks == ["aaaa bbbb cccc", "cccc dddd eeee"]


def test_chunks_never_mix_pages_and_index_restarts() -> None:
    pages = [
        ExtractedPage(number=1, text="aaaa bbbb cccc"),
        ExtractedPage(number=2, text=""),
        ExtractedPage(number=3, text="dddd"),
    ]

    chunks = chunk_pages(pages, max_chars=10, overlap_chars=0)

    assert chunks == [
        TextChunk(page_number=1, index=0, content="aaaa bbbb"),
        TextChunk(page_number=1, index=1, content="cccc"),
        TextChunk(page_number=3, index=0, content="dddd"),
    ]


@pytest.mark.parametrize(
    ("max_chars", "overlap_chars"),
    [(0, 0), (1, 0), (100, -1), (100, 50), (100, 100)],
)
def test_rejects_invalid_sizes(max_chars: int, overlap_chars: int) -> None:
    with pytest.raises(ValueError, match="_chars"):
        split_text("texto", max_chars=max_chars, overlap_chars=overlap_chars)


@pytest.mark.parametrize("seed", range(50))
def test_rules_hold_for_varied_texts(seed: int) -> None:
    """Testa textos variados. O seed permite repetir um caso que falhar."""
    rng = random.Random(seed)
    separators = [" ", " ", " ", ". ", "\n", "\n\n", "  "]
    # Palavras numeradas são únicas, então cada chunk só tem uma posição possível
    words = [f"p{number}{'x' * rng.randint(0, 12)}" for number in range(600)]
    text = "".join(word + rng.choice(separators) for word in words).strip()
    max_chars = rng.randint(100, DEFAULT_MAX_CHARS)
    overlap_chars = rng.randint(0, min(DEFAULT_OVERLAP_CHARS, max_chars // 2 - 1))

    chunks = split_text(text, max_chars=max_chars, overlap_chars=overlap_chars)

    previous_start = -1
    previous_end = 0
    for chunk in chunks:
        assert 0 < len(chunk) <= max_chars
        # O chunk é uma cópia exata de um trecho do texto...
        start = text.index(chunk)
        # ...avança em relação ao anterior, sem repetir além do limite...
        assert start > previous_start
        assert previous_end - start <= overlap_chars
        # ...e só pode haver espaços entre os dois
        assert text[previous_end:start].strip() == ""
        previous_start, previous_end = start, start + len(chunk)
    assert previous_end == len(text)
