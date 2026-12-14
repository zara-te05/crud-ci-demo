import pytest
from fastapi.testclient import TestClient

from crud_app.api import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path / "api.db"))
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_crud_flow(client):
    r = client.post("/tasks", json={"title": "Desde la API"})
    assert r.status_code == 201
    task = r.json()
    assert task == {"id": 1, "title": "Desde la API", "done": False}

    assert client.get("/tasks").json() == [task]
    assert client.get("/tasks/1").json() == task

    r = client.patch("/tasks/1", json={"done": True})
    assert r.status_code == 200
    assert r.json()["done"] is True

    r = client.delete("/tasks/1")
    assert r.status_code == 204
    assert client.get("/tasks").json() == []


def test_not_found(client):
    assert client.get("/tasks/99").status_code == 404
    assert client.patch("/tasks/99", json={"done": True}).status_code == 404
    assert client.delete("/tasks/99").status_code == 404


def test_validation(client):
    assert client.post("/tasks", json={"title": ""}).status_code == 422
    assert client.post("/tasks", json={}).status_code == 422
    # Solo espacios: pasa Pydantic pero lo rechaza el repositorio
    assert client.post("/tasks", json={"title": "   "}).status_code == 422
