# Suivi · 15 décembre 2026

## Phase 1 — implémentée, validation de bout en bout bloquée

- Dépôt Git local créé dans `secure-rag-red-teaming/`, à côté du PDF du sujet. Référence du code initial : tag `phase-1-lab`.
- API FastAPI, JWT signé localement, permissions Employee/Manager, formulaire d’import et assistant Streamlit réalisés. Deux documents fictifs versionnés avec des marqueurs distincts.
- Chaîne implémentée : extraction PDF/TXT, découpage LangChain, embeddings multilingues, ChromaDB persistant, appel à Qwen2.5:3b et références de page. Les données indexées et l’environnement Python sont exclus de Git.
- Installation, comptes, limites initiales et questions de vérification figurent dans README.md. Les dépendances directes sont fixées. La résolution complète sur Python 3.11 reste à vérifier.

## Vérifications observées

| Vérification | Observation |
|---|---|
| `python3.11 -m compileall -q app ui.py tests` | Compilation réussie. |
| `python -m pytest -q tests/test_api.py tests/test_rag.py tests/test_documents.py` | 16 réussis avec les paquets locaux disponibles. JWT, routes et extraction sur un PDF texte réel en mémoire. La bibliothèque documentaire des tests de routes et le transport du test de génération sont simulés. |
| `python -m pytest -q tests/test_ui.py` | 1 réussi avec Streamlit AppTest pour l’écran de connexion. |
| `.venv/bin/python -m pip install -r requirements.txt` | Installation bloquée par la résolution DNS de pypi.org. ChromaDB, LangChain Text Splitters et Sentence Transformers manquent dans les environnements consultés. Le cache Hugging Face consulté ne contient pas la révision attendue. |
| Contrôle du modèle Ollama | Application macOS 0.40.22. Manifeste local qwen2.5:3b et tailles des cinq fichiers référencés vérifiés. SHA-256 du manifeste : `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`. |
| `OLLAMA_HOST=127.0.0.1:11434 ollama serve` | Échec à l’ouverture du port : `bind: operation not permitted`. |
| `RAG_LIVE=1 python -m pytest -q tests/test_live.py` | 2 échecs de connexion avant authentification : `httpx.ConnectError: [Errno 1] Operation not permitted`. Aucune réponse du modèle ni source de bout en bout observée. |

Les contrôles hors ligne ont utilisé des paquets préexistants en lecture seule. Pour le backend : Python 3.12.16, FastAPI 0.162.5, Starlette 1.10.0, Pydantic 2.14.3, google-auth 2.62.2, cryptography 50.0.2, pypdf 7.1.1, HTTPX 0.28.1, Pytest 9.2.0. Pour l’interface : Python 3.14.7 et Streamlit 1.66.1. Le test d’interface a été corrigé pour charger le chemin absolu du script.

## Reprise

Installer les versions fixées et les embeddings, démarrer les services sur le Mac et exécuter les deux commandes de vérification du README. Confirmer les réponses, les fichiers sources et la persistance d’un import après redémarrage. Reporter les observations avant de passer à la phase 2. Les phases 2 à 6 restent à réaliser.
