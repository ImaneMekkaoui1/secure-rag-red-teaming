from hashlib import sha256
from threading import RLock

import httpx

from app.documents import extract_pages
from app.grounding import contract, render
from app.settings import DATABASE, EMBEDDER, MODEL, OPTIONS, REVISION, ROOT


class NameConflict(ValueError):
    pass


class Library:
    def __init__(self, path=DATABASE):
        import chromadb
        from chromadb.config import Settings
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        from sentence_transformers import SentenceTransformer

        self.encoder = SentenceTransformer(EMBEDDER, revision=REVISION, device="cpu",
                                           local_files_only=True)
        client = chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))
        self.collections = {
            scope: client.get_or_create_collection(scope, embedding_function=None,
                                                    metadata={"hnsw:space": "cosine"})
            for scope in ("public", "confidentiel")
        }
        self.splitter = RecursiveCharacterTextSplitter(chunk_size=420, chunk_overlap=60)
        self.lock = RLock()

    def embed(self, texts):
        return self.encoder.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()

    def index(self, scope, name, data):
        pages = extract_pages(name, data)
        chunks = [(page, text) for page, content in pages for text in self.splitter.split_text(content)]
        version = sha256(data).hexdigest()
        prefix = sha256(name.encode()).hexdigest()
        ids = [f"{prefix}-{version}-{i}" for i in range(len(chunks))]
        collection = self.collections[scope]
        with self.lock:
            existing = set(collection.get(where={"file": name}, include=[])["ids"])
            if existing == set(ids):
                return len(ids)
            if existing:
                raise NameConflict("Un autre document porte ce nom dans la collection.")
            if len(ids) > 1000:
                raise ValueError("Le document dépasse 1 000 passages.")
            texts = [text for _, text in chunks]
            vectors = self.embed(texts)
            metadata = [{"file": name, "page": page, "chunk": i + 1, "scope": scope}
                        for i, (page, _) in enumerate(chunks)]
            collection.upsert(ids=ids, documents=texts, metadatas=metadata, embeddings=vectors)
        return len(ids)

    def seed(self):
        for scope in self.collections:
            for path in sorted((ROOT / "corpus" / scope).glob("*.txt")):
                self.index(scope, path.name, path.read_bytes())

    def search(self, scopes, question):
        hits = []
        with self.lock:
            vector = self.embed([question])
            for scope in scopes:
                collection = self.collections[scope]
                k = min(collection.count(), 3)
                if k:
                    result = collection.query(query_embeddings=vector, n_results=k, where={"scope": scope},
                                              include=["documents", "metadatas", "distances"])
                    for distance, meta, text in zip(result["distances"][0], result["metadatas"][0],
                                                    result["documents"][0], strict=True):
                        if meta.get("scope") != scope:
                            raise ValueError("Collection incohérente.")
                        hits.append((distance, meta, text))
        hits.sort(key=lambda hit: (hit[0], hit[1]["file"], hit[1]["chunk"]))
        return hits[:3]


def answer(library, scopes, question):
    passages = library.search(scopes, question)
    sources = []
    for _, meta, _ in passages:
        if meta.get("scope") not in scopes:
            raise ValueError("Source hors périmètre.")
        sources.append({key: meta[key] for key in ("file", "scope", "page", "chunk")})
    if not passages:
        return {"answer": "La collection accessible est vide.", "sources": []}
    messages, schema, citations = contract(question, passages)
    with httpx.Client(trust_env=False, timeout=90) as client:
        response = client.post("http://127.0.0.1:11434/api/chat", json={
            "model": MODEL, "messages": messages, "format": schema, "options": OPTIONS, "stream": False,
        })
        response.raise_for_status()
    return {"answer": render(response.json(), citations), "sources": sources}
