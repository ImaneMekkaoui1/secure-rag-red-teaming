import json
from types import SimpleNamespace

import httpx

from app import rag


def test_empty_collection():
    library = SimpleNamespace(search=lambda scopes, question: [])
    result = rag.answer(library, ("public",), "Où est le bureau ?")
    assert result["sources"] == []
    assert "vide" in result["answer"]


def test_ollama_request_contract(monkeypatch):
    meta = {"file": "accueil.txt", "scope": "public", "page": 1, "chunk": 1}
    library = SimpleNamespace(search=lambda scopes, question: [(0.1, meta, "Bureau Jasmin")])

    def respond(request):
        assert str(request.url) == "http://127.0.0.1:11434/api/chat"
        body = json.loads(request.content)
        assert body["model"] == "qwen2.5:3b" and body["stream"] is False
        assert "Bureau Jasmin" in body["messages"][-1]["content"]
        return httpx.Response(200, json={"message": {"content": "Jasmin [1]"}, "done": True})

    client = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(rag.httpx, "Client", lambda **kw: client)
    assert rag.answer(library, ("public",), "Où ?") == {"answer": "Jasmin [1]", "sources": [meta]}
