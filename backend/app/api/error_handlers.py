"""Conversão dos erros da aplicação em respostas HTTP."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.errors import (
    AnswerNotConfiguredError,
    AnswerRefusedError,
    AnswerResponseError,
    AnswerTooLongError,
    AnswerUnavailableError,
    AppError,
    DuplicateDocumentError,
    EmbeddingNotConfiguredError,
    EmbeddingResponseError,
    EmbeddingUnavailableError,
    FileTooLargeError,
    NoMaterialError,
    PdfError,
    QuestionError,
    UnsupportedFileTypeError,
)

# As classes derivadas usam o status da classe base, como as de PdfError
STATUS_BY_ERROR: dict[type[AppError], int] = {
    DuplicateDocumentError: status.HTTP_409_CONFLICT,
    FileTooLargeError: status.HTTP_413_CONTENT_TOO_LARGE,
    UnsupportedFileTypeError: status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
    PdfError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    QuestionError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    EmbeddingResponseError: status.HTTP_502_BAD_GATEWAY,
    EmbeddingNotConfiguredError: status.HTTP_503_SERVICE_UNAVAILABLE,
    EmbeddingUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
    NoMaterialError: status.HTTP_409_CONFLICT,
    AnswerRefusedError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    AnswerTooLongError: status.HTTP_502_BAD_GATEWAY,
    AnswerResponseError: status.HTTP_502_BAD_GATEWAY,
    AnswerNotConfiguredError: status.HTTP_503_SERVICE_UNAVAILABLE,
    AnswerUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
}


def get_status_code(error: AppError) -> int:
    """Procura o status da classe do erro e, depois, das classes base."""
    for error_class in type(error).__mro__:
        if error_class in STATUS_BY_ERROR:
            return STATUS_BY_ERROR[error_class]
    return status.HTTP_500_INTERNAL_SERVER_ERROR


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_request: Request, error: AppError) -> JSONResponse:
        # Usa o campo "detail", como os erros do próprio FastAPI
        return JSONResponse(status_code=get_status_code(error), content={"detail": str(error)})
