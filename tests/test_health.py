
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_application_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_health():
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "postgres",
    }


def test_redis_health():
    response = client.get("/health/redis")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "redis",
    }
