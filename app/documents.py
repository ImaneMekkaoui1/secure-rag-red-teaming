from io import BytesIO
from pathlib import Path
from unicodedata import category

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.settings import MAX_BYTES, MAX_CHARS


def valid_text(text: str) -> bool:
    return all(ch in "\t\r\n" or category(ch) not in {"Cc", "Cf", "Cs"} for ch in text)


def extract_pages(name: str, data: bytes) -> list[tuple[int, str]]:
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Fichier vide ou supérieur à 5 Mio.")
    if not name or len(name) > 150 or "/" in name or "\\" in name or not name.isprintable():
        raise ValueError("Nom de fichier invalide.")
    extension = Path(name).suffix.lower()
    if extension == ".txt":
        try:
            pages = [data.decode("utf-8-sig")]
        except UnicodeDecodeError as exc:
            raise ValueError("Le fichier TXT doit être encodé en UTF-8.") from exc
    elif extension == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Signature PDF absente.")
        try:
            reader = PdfReader(BytesIO(data))
            if reader.is_encrypted or len(reader.pages) > 100:
                raise ValueError("PDF chiffré ou supérieur à 100 pages.")
            pages = []
            total = 0
            for page in reader.pages:
                text = page.extract_text() or ""
                total += len(text)
                if total > MAX_CHARS:
                    raise ValueError("Trop de texte extrait.")
                pages.append(text)
        except (PyPdfError, OSError) as exc:
            raise ValueError("PDF illisible.") from exc
    else:
        raise ValueError("Formats acceptés : PDF texte et TXT.")
    if sum(map(len, pages)) > MAX_CHARS:
        raise ValueError("Trop de texte extrait.")
    result = [(i, text.strip()) for i, text in enumerate(pages, 1) if text.strip()]
    if not result or any(not valid_text(text) for _, text in result):
        raise ValueError("Texte inexploitable. Les PDF numérisés nécessitent un OCR.")
    return result
