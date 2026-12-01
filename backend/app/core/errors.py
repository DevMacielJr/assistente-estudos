"""Erros da aplicação.

Os services usam estes erros sem depender do HTTP. O arquivo
``api/error_handlers.py`` os converte em respostas da API. As mensagens podem
ser mostradas ao usuário, então não devem ter detalhes internos.
"""


class AppError(Exception):
    """Base dos erros esperados pela aplicação."""


# --- Arquivo enviado ---


class FileTooLargeError(AppError):
    def __init__(self, max_bytes: int) -> None:
        super().__init__(f"O arquivo passa do limite de {max_bytes // (1024 * 1024)} MB.")


class UnsupportedFileTypeError(AppError):
    def __init__(self) -> None:
        super().__init__("Envie um arquivo PDF.")


class DuplicateDocumentError(AppError):
    def __init__(self) -> None:
        super().__init__("Este arquivo já foi enviado.")


# --- Leitura do PDF ---


class PdfError(AppError):
    """Base dos erros de leitura de PDF."""


class InvalidPdfError(PdfError):
    def __init__(self) -> None:
        super().__init__("O arquivo não é um PDF válido ou está corrompido.")


class PasswordProtectedPdfError(PdfError):
    def __init__(self) -> None:
        super().__init__("O PDF está protegido por senha. Remova a senha e tente novamente.")


class TooManyPagesError(PdfError):
    def __init__(self, page_count: int, max_pages: int) -> None:
        super().__init__(f"O PDF tem {page_count} páginas, e o limite é {max_pages}.")


class PdfWithoutTextError(PdfError):
    def __init__(self) -> None:
        super().__init__(
            "Nenhum texto foi encontrado no PDF. Ele pode ter sido escaneado, "
            "e imagens de texto ainda não são reconhecidas."
        )


# --- Pergunta ---


class QuestionError(AppError):
    """Base dos erros de validação da pergunta."""


class EmptyQuestionError(QuestionError):
    def __init__(self) -> None:
        super().__init__("Escreva uma pergunta.")


class QuestionTooLongError(QuestionError):
    def __init__(self, max_chars: int) -> None:
        super().__init__(f"A pergunta passa do limite de {max_chars} caracteres.")


# --- Serviço de embeddings ---


class EmbeddingError(AppError):
    """Base dos erros do serviço de embeddings."""


class EmbeddingNotConfiguredError(EmbeddingError):
    def __init__(self) -> None:
        super().__init__(
            "O serviço de embeddings não está configurado corretamente. "
            "Verifique VOYAGE_API_KEY e VOYAGE_BASE_URL no arquivo .env."
        )


class EmbeddingUnavailableError(EmbeddingError):
    def __init__(self) -> None:
        super().__init__(
            "O serviço de embeddings está indisponível ou atingiu o limite de uso. "
            "Tente novamente em alguns minutos."
        )


class EmbeddingResponseError(EmbeddingError):
    def __init__(self) -> None:
        super().__init__("O serviço de embeddings não conseguiu processar o texto.")
