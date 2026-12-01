"""Testes da conversão dos erros em status HTTP."""

import pytest

from app.api.error_handlers import get_status_code
from app.core.errors import AppError, EmptyQuestionError, QuestionTooLongError


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (EmptyQuestionError(), 422),
        (QuestionTooLongError(1000), 422),
        # Um erro sem status definido não deve parecer culpa do usuário
        (AppError(), 500),
    ],
)
def test_get_status_code(error: AppError, status_code: int) -> None:
    assert get_status_code(error) == status_code
