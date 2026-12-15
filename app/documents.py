from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.settings import MAX_BYTES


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
            pages = [page.extract_text() or "" for page in reader.pages]
        except (PyPdfError, OSError) as exc:
            raise ValueError("PDF illisible.") from exc
    else:
        raise ValueError("Formats acceptés : PDF texte et TXT.")
    result = [(i, text.strip()) for i, text in enumerate(pages, 1) if text.strip()]
    if not result or any("\x00" in text for _, text in result):
        raise ValueError("Texte inexploitable. Les PDF numérisés nécessitent un OCR.")
    return result
