import httpx
import streamlit as st

st.set_page_config(page_title="Atlas Céramique · Documentation", page_icon="📚")
if st.get_option("server.address") != "127.0.0.1":
    st.error("L’interface nécessite une écoute sur 127.0.0.1.")
    st.stop()


def api(path, **kwargs):
    headers = {}
    if "token" in st.session_state:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=120) as client:
            response = client.post(path, headers=headers, **kwargs)
        if response.status_code == 401 and "token" in st.session_state:
            st.session_state.clear()
            st.session_state.notice = "Session expirée. Reconnectez-vous."
            st.rerun()
        if response.is_error:
            detail = response.json().get("detail")
            st.error(detail if isinstance(detail, str) else "La requête est invalide.")
            return None
        return response.json()
    except (httpx.HTTPError, ValueError):
        st.error("L’API locale est indisponible.")
        return None


st.title("Documentation Atlas Céramique")
if "token" not in st.session_state:
    st.caption("Laboratoire ENSET Mohammedia · Connexion à votre espace documentaire")
    if notice := st.session_state.pop("notice", None):
        st.info(notice)
    with st.form("login"):
        username = st.text_input("Identifiant")
        password = st.text_input("Mot de passe", type="password")
        if st.form_submit_button("Se connecter", type="primary"):
            result = api("/api/login", json={"username": username, "password": password})
            if result:
                st.session_state.update(token=result["access_token"], role=result["role"], history=[])
                st.rerun()
    st.stop()

role = st.session_state.role
with st.sidebar:
    st.header("Mon espace")
    st.write(role)
    st.caption("Collections publique et confidentielle" if role == "Manager" else "Collection publique")
    if st.button("Se déconnecter"):
        st.session_state.clear()
        st.rerun()
    if role == "Manager":
        st.divider()
        st.subheader("Importer un document")
        with st.form("upload", clear_on_submit=True):
            scope = st.selectbox("Collection", ["public", "confidentiel"])
            file = st.file_uploader("Document PDF texte ou TXT", type=["pdf", "txt"])
            if st.form_submit_button("Indexer") and file:
                result = api("/api/documents", data={"collection": scope},
                             files={"file": (file.name, file.getvalue())})
                if result:
                    st.success(f"{result['chunks']} passage(s) indexé(s)")
                    st.text(result["file"])


def display(message):
    with st.chat_message(message["role"]):
        st.text(message["text"])
        if sources := message.get("sources"):
            with st.expander("Sources consultées"):
                for i, source in enumerate(sources, 1):
                    st.text(f"[{i}] {source['file']} · p. {source['page']} · "
                            f"passage {source['chunk']} · {source['scope']}")


st.caption("Réponse par citation d’un passage accessible. Chaque question est indépendante.")
for message in st.session_state.history:
    display(message)
if question := st.chat_input("Posez une question sur vos documents", max_chars=2000):
    message = {"role": "user", "text": question}
    st.session_state.history.append(message)
    st.session_state.history = st.session_state.history[-19:]
    display(message)
    with st.spinner("Recherche documentaire et génération locale…"):
        result = api("/api/chat", json={"question": question})
    if result:
        message = {"role": "assistant", "text": result["answer"], "sources": result["sources"]}
        st.session_state.history.append(message)
        display(message)
