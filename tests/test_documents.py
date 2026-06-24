import io

import pytest

from app import documents as docs


# ---- builders for real in-memory files ----------------------------------

def make_docx(text: str) -> bytes:
    import docx

    d = docx.Document()
    for line in text.split("\n"):
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def make_pptx(text: str) -> bytes:
    from pptx import Presentation
    from pptx.util import Inches

    p = Presentation()
    slide = p.slides.add_slide(p.slide_layouts[6])  # blank
    tb = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(2))
    tb.text_frame.text = text
    buf = io.BytesIO()
    p.save(buf)
    return buf.getvalue()


def make_blank_pdf() -> bytes:
    from pypdf import PdfWriter

    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


# ---- detect_kind ---------------------------------------------------------

@pytest.mark.parametrize("name,kind", [
    ("a.pdf", "pdf"), ("a.docx", "docx"), ("a.pptx", "pptx"),
    ("a.md", "markdown"), ("a.markdown", "markdown"),
    ("a.txt", "text"), ("README.TXT", "text"),
])
def test_detect_kind(name, kind):
    assert docs.detect_kind(name) == kind


def test_detect_kind_unsupported():
    with pytest.raises(docs.UnsupportedDocument):
        docs.detect_kind("malware.exe")


# ---- extraction per format ----------------------------------------------

def test_extract_markdown():
    text, pages, warns = docs.extract_text("notes.md", b"# Title\n\nHello **world**")
    assert "Hello" in text and warns == []


def test_extract_txt_unicode():
    text, _, _ = docs.extract_text("u.txt", "café 😀 ünïcode".encode("utf-8"))
    assert "café" in text and "😀" in text


def test_extract_docx():
    data = make_docx("First paragraph.\nSecond paragraph here.")
    text, _, warns = docs.extract_text("d.docx", data)
    assert "First paragraph" in text and "Second paragraph" in text


def test_extract_pptx():
    data = make_pptx("Slide content about pelicans")
    text, slides, _ = docs.extract_text("p.pptx", data)
    assert "pelicans" in text and slides == 1


def test_extract_blank_pdf_warns_no_text():
    data = make_blank_pdf()
    text, pages, warns = docs.extract_text("blank.pdf", data)
    assert text == "" and pages == 1 and warns


def test_extract_missing_parser_degrades(monkeypatch):
    # simulate pypdf import failure
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "pypdf" or name.startswith("pypdf."):
            raise ImportError("no pypdf")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    text, _, warns = docs.extract_text("x.pdf", b"%PDF-1.4 ...")
    assert text == "" and any("not installed" in w for w in warns)


# ---- chunking ------------------------------------------------------------

def test_chunk_empty():
    assert docs.chunk_text("") == []


def test_chunk_small_text_single_chunk():
    assert docs.chunk_text("hello world", chunk_tokens=10) == ["hello world"]


def test_chunk_overlap_and_boundaries():
    words = " ".join(f"w{i}" for i in range(100))
    chunks = docs.chunk_text(words, chunk_tokens=40, overlap=10)
    assert len(chunks) >= 2
    # overlap: last 10 words of chunk0 reappear at start of chunk1
    c0 = chunks[0].split()
    c1 = chunks[1].split()
    assert c0[-10:] == c1[:10]


def test_chunk_overlap_clamped():
    # overlap >= chunk_tokens should not infinite-loop
    chunks = docs.chunk_text("a b c d e", chunk_tokens=2, overlap=5)
    assert chunks and all(c.strip() for c in chunks)
