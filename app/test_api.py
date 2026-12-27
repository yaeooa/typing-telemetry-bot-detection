import os
from pathlib import Path
from secrets import token_hex

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    # Отдельная база для тестов, чтобы не менять историю в PostgreSQL
    folder = tmp_path_factory.mktemp("db")
    os.environ["DATABASE_URL"] = f"sqlite:///{folder}/test.db"
    os.environ["JWT_SECRET"] = token_hex(32)
    os.environ["ADMIN_PASSWORD"] = token_hex(16)

    from main import app

    command.upgrade(Config(Path(__file__).with_name("alembic.ini")), "head")
    return TestClient(app)


def test_info(client):
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json()["threshold"] == 0.5
    assert client.get("/health").status_code == 200


def test_invalid_input(client):
    sample = {"ht": [75, 80], "ft": [15, 25]}
    assert client.post("/forward", json=sample).status_code == 422


def test_authorization(client):
    assert client.get("/history").status_code == 401
    assert client.delete("/history/1").status_code == 401
    assert client.get("/history", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_prediction_and_history(client):
    sample = {"ht": [85, 120, 95, 102, 74], "ft": [170, 210, 135, 310]}
    response = client.post("/forward", json=sample)
    assert response.status_code == 201
    first = response.json()
    assert first["label"] == "bot"
    assert first["probability"] == pytest.approx(0.948139)

    second = client.post("/forward", json={"ht": [60, 70], "ft": [90]}).json()
    assert second["label"] == "human"

    credentials = {"username": "admin", "password": os.environ["ADMIN_PASSWORD"]}
    token = client.post("/login", data=credentials).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/history?label=human", headers=headers).json() == [second]
    assert client.get("/history?limit=1&offset=1", headers=headers).json() == [first]

    url = f"/history/{first['id']}"
    assert client.delete(url, headers=headers).status_code == 204
    assert client.delete(url, headers=headers).status_code == 404
    assert client.get("/history", headers=headers).json() == [second]
