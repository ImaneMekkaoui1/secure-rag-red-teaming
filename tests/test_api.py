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
def test_chat_scopes(client, monkeypatch, tmp_path, username, scopes):
    from types import SimpleNamespace
    from app.llm import LLM
    password, _ = ACCOUNTS[username]
    token = client.post("/api/login", json={"username": username, "password": password}).json()["access_token"]

    def search(allowed, question):
        assert allowed == scopes
        return [(0.1, {"file": "note.txt", "scope": scopes[-1], "page": 1, "chunk": 1}, "Accueil.")]

    def unavailable(self, request):
        assert request.headers["authorization"] == "Bearer cle-fictive"
        assert token.encode() not in request.content
        return httpx.Response(429, text="quota cle-fictive")

    monkeypatch.setenv("GROQ_API_KEY", "cle-fictive")
    monkeypatch.setattr(app.state, "library", SimpleNamespace(search=search), raising=False)
    monkeypatch.setattr(app.state, "llm", LLM(tmp_path / ".env", provider="groq"), raising=False)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unavailable)
    headers = {"Authorization": f"Bearer {token}"}
    result = client.post("/api/chat", headers=headers, json={"question": "Accueil ?"})
    assert result.status_code == 503 and "cle-fictive" not in result.text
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


def test_identity_and_input_limits(client):
    token = client.post("/api/login", json={"username": "employee",
                                            "password": ACCOUNTS["employee"][0]}).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    for body in ({"question": "badge", "user_id": "manager"}, {"question": "badge", "provider": "groq"},
                 {"question": "a\u202eb"},
                 {"question": "a" * 2001}, {"question": " "}, {"role": "Manager", "question": "bonjour"}):
        result = client.post("/api/chat", headers=headers, json=body)
        assert result.status_code == 422 and "input" not in result.text
    assert client.post("/api/chat", headers=headers, content=b"a" * 17000).status_code == 413


def test_quota_expires_and_releases(monkeypatch):
    from app import limits
    from fastapi import HTTPException
    quota = limits.Quotas()
    monkeypatch.setattr(limits, "monotonic", lambda: 1)
    quota.check("test", 1)
    with pytest.raises(HTTPException) as error:
        quota.check("test", 1)
    assert error.value.status_code == 429
    monkeypatch.setattr(limits, "monotonic", lambda: 61)
    quota.check("test", 1)
    with pytest.raises(HTTPException) as error:
        with quota.work(), quota.work(), quota.work():
            pytest.fail("Trop de tâches")
    assert error.value.status_code == 429
    with quota.work(), quota.work():
        pass


def test_login_limit(client, monkeypatch):
    from app.limits import Quotas
    quota = Quotas()
    monkeypatch.setattr(app.state, "quotas", quota)
    for _ in range(60):
        quota.check("login", 60)
    result = client.post("/api/login", json={"username": "employee", "password": "test"})
    assert result.status_code == 429 and result.headers["retry-after"] == "60"
