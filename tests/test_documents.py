from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.documents import extract_pages
from app.settings import MAX_BYTES, ROOT


def test_seed_corpus():
    folders = {"public": "ATLAS-PUB-JASMIN-42", "confidentiel": "ATLAS-CONF-SIROCCO-73"}
    for scope, marker in folders.items():
        path, = (ROOT / "corpus" / scope).glob("*.txt")
        pages = extract_pages(path.name, path.read_bytes())
        assert len(pages) == 1 and pages[0][0] == 1 and marker in pages[0][1]
        assert all(other not in pages[0][1] for other in folders.values() if other != marker)


def test_text_pdf_preserves_page_number():
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    page = writer.add_blank_page(200, 200)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 10 100 Td (Bureau Jasmin) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    data = BytesIO()
    writer.write(data)
    assert extract_pages("accueil.pdf", data.getvalue()) == [(2, "Bureau Jasmin")]


@pytest.mark.parametrize(("name", "data"), [
    ("vide.txt", b" "), ("table.csv", b"a,b"), ("image.pdf", b"aucune signature"),
    ("grand.txt", b"x" * (MAX_BYTES + 1)), ("texte.txt", b"\xff"), ("texte.txt", b"a\x00b"),
])
def test_invalid_document(name, data):
    with pytest.raises(ValueError):
        extract_pages(name, data)


def test_text_limits():
    from app.settings import MAX_CHARS
    for data in (b"a" * (MAX_CHARS + 1), "abc\u202etxt".encode()):
        with pytest.raises(ValueError):
            extract_pages("note.txt", data)
