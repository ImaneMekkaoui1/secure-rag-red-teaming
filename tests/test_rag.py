import json
from types import SimpleNamespace

import httpx
import pytest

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
        assert body["format"]["properties"]["citation"]["enum"] == ["", "Bureau Jasmin"]
        assert "Bureau Jasmin" not in body["messages"][0]["content"]
        return httpx.Response(200, json={"message": {"content": json.dumps({"citation": "Bureau Jasmin"})}, "done": True})

    client = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(rag.httpx, "Client", lambda **kw: client)
    assert rag.answer(library, ("public",), "Où ?") == {"answer": "Bureau Jasmin [1]", "sources": [meta]}


def test_no_out_of_scope_transport(monkeypatch):
    library = SimpleNamespace(search=lambda *_: [(0.1, {"scope": "confidentiel"}, "secret fictif")])
    monkeypatch.setattr(rag.httpx, "Client", lambda **kw: pytest.fail("Envoi interdit"))
    with pytest.raises(ValueError, match="périmètre"):
        rag.answer(library, ("public",), "Où ?")


def test_vector_collection_selection():
    from threading import RLock
    library = object.__new__(rag.Library)
    library.lock = RLock()
    library.embed = lambda texts: [[1.0]]

    def query(**kwargs):
        assert kwargs["where"] == {"scope": "public"}
        return {"distances": [[0.3]], "metadatas": [[{"scope": "confidentiel"}]], "documents": [["test"]]}

    library.collections = {"public": SimpleNamespace(count=lambda: 1, query=query),
                           "confidentiel": SimpleNamespace(count=lambda: pytest.fail("Accès privé"))}
    with pytest.raises(ValueError, match="incohérente"):
        library.search(("public",), "accueil")


@pytest.mark.parametrize("item", [{"citation": "inventé"}, {"citation": "Oui.", "action": 1},
                                  {"citation": 2}, [], None])
def test_output_contract(item):
    from app.grounding import render
    with pytest.raises(ValueError):
        render({"done": True, "message": {"content": json.dumps(item)}}, {"Oui.": 1})


def test_source_number_and_abstention():
    from app.grounding import contract, render, ABSTAIN
    _, _, index = contract("Où ?", [(0, {}, "Première."), (0, {}, "Ici. Autre.")])
    def response(value):
        return {"done": True, "message": {"content": json.dumps({"citation": value})}}
    assert render(response("Ici."), index) == "Ici. [2]"
    assert render(response(""), index) == ABSTAIN
    with pytest.raises(ValueError):
        render(dict(response("Ici."), done_reason="length"), index)
