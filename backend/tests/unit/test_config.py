"""Testes das configurações."""

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy import make_url

from app.core.config import Settings


def test_database_url_preserves_special_characters_in_password() -> None:
    password = "p@ss/w:rd#1"
    settings = Settings(
        postgres_user="user",
        postgres_password=SecretStr(password),
        postgres_db="db",
        postgres_host="host",
        postgres_port=5432,
    )

    rendered_url = settings.database_url.render_as_string(hide_password=False)

    assert make_url(rendered_url).password == password
    assert make_url(rendered_url).host == "host"
    assert password not in repr(settings)


def test_missing_password_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_USER", "user")
    monkeypatch.setenv("POSTGRES_DB", "db")
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)

    with pytest.raises(ValidationError, match="postgres_password"):
        Settings()


def test_rejects_unknown_llm_provider() -> None:
    with pytest.raises(ValidationError, match="llm_provider"):
        Settings(llm_provider="outro")


def test_rejects_unknown_effort() -> None:
    with pytest.raises(ValidationError, match="anthropic_effort"):
        Settings(anthropic_effort="altissimo")
