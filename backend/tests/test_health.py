from fastapi.testclient import TestClient

from src.app.application import create_app
from src.config.settings import Settings

client = TestClient(create_app(Settings()))


def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"message": "ok", "statusCode": 200, "data": None}
