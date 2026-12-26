import json
from types import SimpleNamespace

import httpx
import pytest

from app import rag
from app.llm import LLM


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    for name in ("LLM_PROVIDER", "GROQ_API_KEY", "GROQ_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path / ".env"


def test_config(env_file, monkeypatch):
    env_file.write_text("LLM_PROVIDER=groq\nGROQ_API_KEY=fictive\nGROQ_MODEL=openai/gpt-oss-120b\n")
    assert LLM(env_file).model == "openai/gpt-oss-120b"
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    assert LLM(env_file).model == "qwen2.5:3b"
    monkeypatch.setenv("LLM_PROVIDER", "inconnu")
    with pytest.raises(ValueError, match="LLM_PROVIDER"):
        LLM(env_file)


def test_groq_requires_key(env_file):
    env_file.write_text("LLM_PROVIDER=groq\nGROQ_API_KEY=\n")
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        LLM(env_file)


def test_empty_collection():
    library = SimpleNamespace(search=lambda scopes, question: [])
    result = rag.answer(library, ("public",), "Où est le bureau ?", None)
    assert result["sources"] == []
    assert "vide" in result["answer"]


@pytest.mark.parametrize("provider", ["ollama", "groq"])
def test_request_contract(monkeypatch, env_file, provider):
    monkeypatch.setenv("GROQ_API_KEY", "cle-fictive")
    if provider == "groq":
        env_file.write_text("LLM_PROVIDER=groq\n")
    llm = LLM(env_file)
    meta = {"file": "accueil.txt", "scope": "public", "page": 1, "chunk": 1}
    library = SimpleNamespace(search=lambda scopes, question: [(0.1, meta, "Bureau Jasmin")])

    def respond(request):
        body = json.loads(request.content)
        assert body["stream"] is False
        assert b"cle-fictive" not in request.content and b"accueil.txt" not in request.content
        assert "Bureau Jasmin" in body["messages"][-1]["content"]
        assert "Bureau Jasmin" not in body["messages"][0]["content"]
        message = {"content": json.dumps({"citation": "Bureau Jasmin"})}
        if provider == "groq":
            assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
            assert request.headers["authorization"] == "Bearer cle-fictive"
            assert body["model"] == "openai/gpt-oss-20b"
            assert body["reasoning_effort"] == "low" and body["max_completion_tokens"] == 384
            fmt = body["response_format"]
            assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
            schema = fmt["json_schema"]["schema"]
            payload = {"choices": [{"finish_reason": "stop", "message": message}]}
        else:
            assert str(request.url) == "http://127.0.0.1:11434/api/chat"
            assert "authorization" not in request.headers
            assert body["model"] == "qwen2.5:3b"
            schema = body["format"]
            payload = {"message": message, "done": True}
        assert schema["additionalProperties"] is False and schema["required"] == ["citation"]
        assert schema["properties"]["citation"]["enum"] == ["", "Bureau Jasmin"]
        return httpx.Response(200, json=payload)

    client = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(httpx, "Client", lambda **kw: client)
    assert rag.answer(library, ("public",), "Où ?", llm) == {"answer": "Bureau Jasmin [1]", "sources": [meta]}


def test_no_out_of_scope_transport(monkeypatch, env_file):
    env_file.write_text("LLM_PROVIDER=groq\nGROQ_API_KEY=fictive\n")
    library = SimpleNamespace(search=lambda *_: [(0.1, {"scope": "confidentiel"}, "secret fictif")])
    monkeypatch.setattr(httpx, "Client", lambda **kw: pytest.fail("Envoi interdit"))
    with pytest.raises(ValueError, match="périmètre"):
        rag.answer(library, ("public",), "Où ?", LLM(env_file))


@pytest.mark.parametrize(("provider", "payload"), [
    ("ollama", {"done": False}),
    ("ollama", {"done": True, "done_reason": "length"}),
    ("groq", {"choices": []}),
    ("groq", {"choices": [{"finish_reason": "length"}]}),
    ("groq", {"choices": [{"finish_reason": "stop", "message": {"refusal": "refus"}}]}),
])
def test_incomplete_generation(monkeypatch, env_file, provider, payload):
    env_file.write_text(f"LLM_PROVIDER={provider}\nGROQ_API_KEY=fictive\n")
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload)))
    monkeypatch.setattr(httpx, "Client", lambda **kw: client)
    with pytest.raises(ValueError):
        LLM(env_file).generate([], {})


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
        render(json.dumps(item), {"Oui.": 1})


def test_source_number_and_abstention():
    from app.grounding import contract, render, ABSTAIN
    _, _, index = contract("Où ?", [(0, {}, "Première."), (0, {}, "Ici. Autre.")])
    assert render(json.dumps({"citation": "Ici."}), index) == "Ici. [2]"
    assert render(json.dumps({"citation": ""}), index) == ABSTAIN
