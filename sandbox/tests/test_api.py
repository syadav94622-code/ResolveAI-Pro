
import pytest

from fastapi.testclient import TestClient

from sandbox.api import app
from sandbox import seed


@pytest.fixture
def client(tmp_path, monkeypatch):

    monkeypatch.setattr(
        seed,
        "DB_PATH",
        tmp_path / "business_test.db"
    )

    with TestClient(app) as test_client:

        yield test_client


def test_health_endpoint(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_collections_endpoint(client):

    response = client.get("/collections")

    assert response.status_code == 200

    assert len(
        response.json()["transactions"]
    ) == 4


def test_dialer_endpoint(client):

    response = client.post(
        "/dialer/check",
        json={"call_time": "20:00"}
    )

    assert response.status_code == 200
    assert response.json()["allowed"] is False


def test_invalid_call_time(client):

    response = client.post(
        "/dialer/check",
        json={"call_time": "invalid"}
    )

    assert response.status_code == 400
