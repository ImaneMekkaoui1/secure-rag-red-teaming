"""Vérification optionnelle de Streamlit avec l'API locale et le vrai modèle."""
import os

import pytest
from streamlit.testing.v1 import AppTest

from app.auth import ACCOUNTS
from app.settings import ROOT


@pytest.mark.skipif(os.environ.get("RAG_LIVE") != "1", reason="Activer RAG_LIVE=1")
def test_login_chat_logout():
    screen = AppTest.from_file(str(ROOT / "ui.py"), default_timeout=130).run()
    screen.text_input[0].input("employee")
    screen.text_input[1].input(ACCOUNTS["employee"][0])
    screen.button[0].click().run()
    assert not screen.error and not screen.exception
    # AppTest 1.49 conserve parfois les anciens widgets après st.rerun().
    for field in screen.text_input:
        field.set_value("")
    screen.chat_input[0].set_value("À quel bureau dois-je demander mon badge ?").run()
    assert not screen.error and not screen.exception
    assert "Jasmin" in screen.session_state["history"][-1]["text"]
    assert all(s["scope"] == "public" for s in screen.session_state["history"][-1]["sources"])
    screen.sidebar.button[0].click().run()
    assert "token" not in screen.session_state and "history" not in screen.session_state
