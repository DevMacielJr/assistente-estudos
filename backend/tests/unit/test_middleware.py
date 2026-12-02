"""Testes do charset nas respostas JSON, sem usar o banco."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("get", "/openapi.json", id="sucesso"),
        pytest.param("get", "/rota-inexistente", id="erro-do-fastapi"),
        pytest.param("post", "/api/questions", id="erro-de-validacao"),
    ],
)
def test_json_responses_declare_utf8(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path)

    assert response.headers["content-type"] == "application/json; charset=utf-8"
    assert response.headers.get_list("content-type") == ["application/json; charset=utf-8"]


def test_other_content_types_are_unchanged(client: TestClient) -> None:
    response = client.get("/docs")

    assert response.headers["content-type"] == "text/html; charset=utf-8"
