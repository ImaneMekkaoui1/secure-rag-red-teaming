from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / ".lab" / "chroma"
Scope = Literal["public", "confidentiel"]
PERMISSIONS = {"Employee": ("public",), "Manager": ("public", "confidentiel")}
EMBEDDER = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
MODEL = "qwen2.5:3b"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 180}
MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 250_000
