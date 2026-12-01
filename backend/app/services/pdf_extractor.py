"""Extração e limpeza do texto de cada página de um PDF."""

import re
import unicodedata
from dataclasses import dataclass
from threading import Lock

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from app.core.errors import (
    InvalidPdfError,
    PasswordProtectedPdfError,
    PdfWithoutTextError,
    TooManyPagesError,
)

# O PDFium não pode ser usado por duas threads ao mesmo tempo, e o FastAPI
# executa rotas síncronas em threads. O lock só vale dentro de um processo, o
# que basta: cada processo carrega a própria cópia da biblioteca.
_pdfium_lock = Lock()

# Marcas que o PDFium usa no lugar do hífen de uma palavra dividida entre linhas
_LINE_BREAK_HYPHENS = re.compile("[\x02￾]\n?")
# Caracteres de controle, exceto \t e \n. O Postgres não aceita \x00 em textos.
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
# Marcadores de lista de fontes como a Wingdings viram códigos sem significado,
# na área de uso privado do Unicode (U+E000 a U+F8FF). Fora do início da linha,
# esses códigos podem ser símbolos de fórmulas.
_PRIVATE_USE_BULLETS = re.compile(
    rf"^([^\S\n]*)[{chr(0xE000)}-{chr(0xF8FF)}](?=[^\S\n])", re.MULTILINE
)
_TRAILING_SPACES = re.compile(r"[^\S\n]+$", re.MULTILINE)
_EXTRA_BLANK_LINES = re.compile(r"\n{3,}")
# Letras unidas em um só caractere atrapalham a busca ("deﬁnição")
_LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    """Texto de uma página. ``number`` é a posição no PDF, a partir de 1."""

    number: int
    text: str


def extract_pages(data: bytes, *, max_pages: int | None = None) -> list[ExtractedPage]:
    """Extrai todas as páginas, inclusive as que não têm texto.

    Manter as páginas vazias preserva a numeração usada nas citações.

    Raises:
        InvalidPdfError: o arquivo, ou uma de suas páginas, não pôde ser lido.
        PasswordProtectedPdfError: o arquivo exige senha.
        TooManyPagesError: o arquivo tem mais de ``max_pages`` páginas.
        PdfWithoutTextError: nenhuma página tem texto.
    """
    with _pdfium_lock:
        raw_texts = _read_raw_texts(data, max_pages)

    pages = [
        ExtractedPage(number=number, text=clean_text(raw_text))
        for number, raw_text in enumerate(raw_texts, start=1)
    ]
    if not any(page.text for page in pages):
        raise PdfWithoutTextError
    return pages


def _read_raw_texts(data: bytes, max_pages: int | None) -> list[str]:
    """Lê o texto de cada página. Só deve ser chamada com o lock ativo."""
    try:
        document = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        if error.err_code == pdfium_c.FPDF_ERR_PASSWORD:
            raise PasswordProtectedPdfError from error
        raise InvalidPdfError from error

    # A memória do PDFium é liberada aqui, sem esperar o coletor de lixo, que
    # poderia agir em outra thread e sem o lock
    try:
        page_count = len(document)
        # Confere o limite antes de gastar tempo lendo as páginas
        if max_pages is not None and page_count > max_pages:
            raise TooManyPagesError(page_count, max_pages)
        return [_read_page(document, index) for index in range(page_count)]
    except pdfium.PdfiumError as error:
        # Ignorar só a página com erro deixaria o material incompleto sem aviso
        raise InvalidPdfError from error
    finally:
        document.close()


def _read_page(document: pdfium.PdfDocument, index: int) -> str:
    page = document[index]
    try:
        text_page = page.get_textpage()
        try:
            # Ignora textos fora da área visível da página
            return str(text_page.get_text_bounded())
        finally:
            text_page.close()
    finally:
        page.close()


def clean_text(raw_text: str) -> str:
    """Limpa problemas comuns da extração e mantém as quebras de linha.

    Uma palavra dividida por hífen no fim da linha é unida de novo. O PDF não
    diz se o hífen fazia parte da palavra, então um termo como "guarda-chuva",
    se dividido nesse ponto, vira "guardachuva".
    """
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = _LINE_BREAK_HYPHENS.sub("", text)
    text = _CONTROL_CHARACTERS.sub("", text)
    # NFC junta letra e acento em um só caractere. NFKC não serve, porque
    # mudaria o sentido de fórmulas: "x²" viraria "x2".
    text = unicodedata.normalize("NFC", text.translate(_LIGATURES))
    text = _PRIVATE_USE_BULLETS.sub(r"\g<1>•", text)
    text = _TRAILING_SPACES.sub("", text)
    text = _EXTRA_BLANK_LINES.sub("\n\n", text)
    return text.strip()
