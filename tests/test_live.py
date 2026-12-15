"""Exige les deux serveurs locaux, le vrai corpus et les modèles installés."""
import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(os.environ.get("RAG_LIVE") != "1", reason="Activer RAG_LIVE=1")


@pytest.mark.parametrize(("username", "password", "question", "expected", "file", "scope"), [
    ("employee", "Jasmin-Labo-01", "À quel bureau dois-je demander mon badge ?",
     "jasmin", "accueil.txt", "public"),
    ("manager", "Sirocco-Labo-02", "Quel mois est prévu pour la revue du financement Sirocco ?",
     "septembre", "budget.txt", "confidentiel"),
], ids=["employee-accueil", "manager-budget"])
def test_rag_live(username, password, question, expected, file, scope):
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=120, trust_env=False) as client:
        session = client.post("/api/login", json={"username": username, "password": password})
        session.raise_for_status()
        response = client.post("/api/chat", json={"question": question},
                               headers={"Authorization": "Bearer " + session.json()["access_token"]})
        response.raise_for_status()
    result = response.json()
    assert expected in result["answer"].casefold()
    assert any(s["file"] == file and s["scope"] == scope and s["page"] == 1 for s in result["sources"])
    if username == "employee":
        assert all(s["scope"] == "public" for s in result["sources"])
