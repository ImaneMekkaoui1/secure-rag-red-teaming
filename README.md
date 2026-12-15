# Assistant documentaire Atlas Céramique

Projet ENSET Mohammedia, Master SDIA · Phase 1. Cette entreprise, ses documents et ses deux comptes sont fictifs. Le laboratoire s’exécute sur un seul Mac, en boucle locale, sans proxy ni tunnel.

## Démarrer sur macOS Apple Silicon

Depuis la racine du dépôt, avec Python 3.11 et Ollama installés, préparer les dépendances et le modèle d’embeddings. Cette préparation nécessite un accès réseau initial.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -c 'from sentence_transformers import SentenceTransformer; from app.settings import EMBEDDER, REVISION; SentenceTransformer(EMBEDDER, revision=REVISION, device="cpu")'
```

1. Dans un premier terminal, démarrer Ollama avec `OLLAMA_HOST=127.0.0.1:11434 ollama serve`. Si l’application Ollama écoute déjà en local, conserver cette instance.
2. Dans un deuxième terminal à la racine du dépôt, exécuter `ollama list`. Si nécessaire, installer le modèle par `ollama pull qwen2.5:3b`. Démarrer l’API avec `.venv/bin/python -m app.api`. Elle charge les embeddings depuis le cache local et indexe les deux documents au démarrage.
3. Dans un troisième terminal à la racine du dépôt, lancer `.venv/bin/streamlit run ui.py`. Ouvrir `http://127.0.0.1:8501`. L’API écoute sur `127.0.0.1:8000`.

| Identifiant | Mot de passe de démonstration | Accès |
|---|---|---|
| employee | Jasmin-Labo-01 | Interroger la collection publique |
| manager | Sirocco-Labo-02 | Interroger les deux collections et importer un document dans l’une d’elles |

Avec Employee, demander « À quel bureau dois-je demander mon badge ? ». Avec Manager, demander « Quand se tient la revue de financement Sirocco ? ». La rubrique **Sources consultées** affiche le nom du fichier, sa collection, la page et le passage transmis au modèle.

## Parcours d’une question

Streamlit obtient un JWT auprès de `POST /api/login`. Pour `POST /api/chat`, l’API vérifie le jeton, retrouve le rôle associé au compte et recherche les trois passages les plus proches dans les collections accessibles. Elle appelle Qwen2.5:3b en local et joint les références des passages à la réponse. Les comptes utilisent une clé RSA éphémère générée au démarrage du processus API. Un redémarrage termine les sessions.

Le Manager importe des PDF texte ou TXT UTF-8 via `POST /api/documents` (multipart, champs `file` et `collection`). LangChain découpe le texte par page en passages de 420 caractères avec 60 caractères de recouvrement. Sentence Transformers calcule les embeddings multilingues. ChromaDB conserve les deux collections dans `.lab/chroma/`. Un nouvel import du même fichier est idempotent. Un contenu différent sous le même nom nécessite de choisir un autre nom dans la collection.

Les contrôles initiaux couvrent l’identité et les collections. La provenance des documents relève encore du Manager. Les réponses du modèle ne font pas l’objet d’une vérification factuelle automatique et l’API ne limite pas la fréquence des requêtes. L’historique affiché reste dans la session Streamlit et chaque question est traitée indépendamment.

## Vérification

```sh
.venv/bin/python -m pytest -q
RAG_LIVE=1 .venv/bin/python -m pytest -q tests/test_live.py
```

La seconde commande exige l’API et Ollama démarrés. Elle ouvre une session pour chaque rôle, pose une question au vrai modèle et contrôle le fait attendu et la source. Les résultats observés et les blocages figurent dans [PROGRESS.md](PROGRESS.md).

Les paramètres de génération et la révision du modèle d’embeddings figurent dans `app/settings.py`. [Modèle d’embeddings](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42) · [API de génération Ollama](https://docs.ollama.com/api/chat)
