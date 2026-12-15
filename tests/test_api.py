import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import app
from app.auth import ACCOUNTS


@pytest.fixture
def client():
    # Sans lifespan : ce groupe vérifie les routes sans charger les modèles.
    return TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 49152))


@pytest.mark.parametrize("username", ["employee", "manager"])
def test_login(client, username):
    password, role = ACCOUNTS[username]
    result = client.post("/api/login", json={"username": username, "password": password})
    assert result.status_code == 200 and result.json()["role"] == role
    assert result.json()["access_token"]


def test_requires_login(client):
    assert client.post("/api/chat", json={"question": "Bonjour"}).status_code == 401
    assert client.post("/api/login", json={"username": "employee", "password": "x"}).status_code == 401


@pytest.mark.parametrize(("username", "scopes"), [
    ("employee", ("public",)), ("manager", ("public", "confidentiel"))
])
def test_chat_scopes(client, monkeypatch, username, scopes):
    from app import api
    password, _ = ACCOUNTS[username]
    token = client.post("/api/login", json={"username": username, "password": password}).json()["access_token"]
    monkeypatch.setattr(app.state, "library", object(), raising=False)

    def generate(library, allowed, question):
        assert allowed == scopes
        raise httpx.ConnectError("Ollama arrêté")

    monkeypatch.setattr(api, "answer", generate)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/chat", headers=headers, json={"question": "Accueil ?"}).status_code == 503
    if username == "employee":
        response = client.post("/api/documents", headers=headers, data={"collection": "public"},
                               files={"file": ("exemple.txt", b"exemple")})
        assert response.status_code == 403


def test_manager_import(client, monkeypatch):
    class Library:
        def index(self, scope, filename, content):
            assert (scope, filename, content) == ("confidentiel", "note.txt", b"note fictive")
            return 1

    monkeypatch.setattr(app.state, "library", Library(), raising=False)
    token = client.post("/api/login", json={"username": "manager", "password": ACCOUNTS["manager"][0]}).json()["access_token"]
    response = client.post("/api/documents", headers={"Authorization": f"Bearer {token}"},
                           data={"collection": "confidentiel"}, files={"file": ("note.txt", b"note fictive")})
    assert response.status_code == 201 and response.json()["chunks"] == 1
