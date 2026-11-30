"""Testes da rota de saúde com uma sessão simulada."""

from collections.abc import Iterator
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.main import create_app


@pytest.fixture
def session() -> Mock:
    return Mock(spec=Session)


@pytest.fixture
def client(session: Mock) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client


def test_returns_200_when_database_responds(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_returns_503_without_leaking_details_when_database_fails(
    client: TestClient, session: Mock
) -> None:
    session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("detalhe-interno"))

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
