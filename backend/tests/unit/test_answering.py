"""Testes da divisão dos chunks em blocos citáveis."""

from app.services.answering import split_into_blocks


def test_short_slide_becomes_one_block() -> None:
    slide = "Autômatos Finitos\n23\n• Máquina de estados finitos"

    assert split_into_blocks(slide) == [slide]


def test_paragraphs_are_never_joined() -> None:
    assert split_into_blocks("Primeiro.\n\n  \nSegundo.") == ["Primeiro.", "Segundo."]


def test_lines_are_packed_up_to_the_limit() -> None:
    lines = ["a" * 10, "b" * 10, "c" * 10]

    assert split_into_blocks("\n".join(lines), max_chars=21) == [
        "a" * 10 + "\n" + "b" * 10,
        "c" * 10,
    ]


def test_long_line_is_split_into_sentences() -> None:
    line = "Primeira frase longa. Segunda frase longa! Terceira?"

    assert split_into_blocks(line, max_chars=25) == [
        "Primeira frase longa.",
        "Segunda frase longa!",
        "Terceira?",
    ]


def test_sentence_longer_than_limit_is_kept_whole() -> None:
    sentence = "x" * 50

    assert split_into_blocks(sentence, max_chars=10) == [sentence]


def test_no_text_is_lost() -> None:
    text = "Título\n\nUma frase. Outra frase longa o bastante.\nLinha final"

    blocks = split_into_blocks(text, max_chars=20)

    assert all(blocks)
    assert "".join(blocks).replace("\n", "").replace(" ", "") == text.replace("\n", "").replace(
        " ", ""
    )
