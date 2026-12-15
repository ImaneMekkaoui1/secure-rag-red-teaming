from streamlit.testing.v1 import AppTest


from app.settings import ROOT


def test_login_screen():
    screen = AppTest.from_file(str(ROOT / "ui.py")).run()
    assert not screen.exception and not screen.error
    assert [item.label for item in screen.text_input] == ["Identifiant", "Mot de passe"]
