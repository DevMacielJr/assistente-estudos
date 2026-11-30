"""Teste da rota de saúde com o Postgres real."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.mark.integration
def test_health_queries_real_database() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
