"""Document ingestion: extraction (pdf/docx/pptx/md/txt) + token-based chunking.

Parser libraries are imported lazily so a missing optional dependency degrades
gracefully (the document is marked failed/partial with a warning) instead of
crashing the request.
"""
from __future__ import annotations

import io
from typing import Optional

from app.helpers import logger


CHUNK_TOKENS = 512
CHUNK_OVERLAP = 64

# extension -> kind
EXT_KIND = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".pptx": "pptx",
    ".md": "markdown",
    ".markdown": "markdown",
    ".txt": "text",
    ".text": "text",
}


class UnsupportedDocument(Exception):
    """Raised for an unsupported file type (maps to HTTP 415)."""


def detect_kind(filename: str) -> str:
    lowered = filename.lower()
    for ext, kind in EXT_KIND.items():
        if lowered.endswith(ext):
            return kind
    raise UnsupportedDocument(f"unsupported file type: {filename}")


# --------------------------------------------------------------------------
# Extraction (lazy imports, graceful degradation)
# --------------------------------------------------------------------------

def _extract_pdf(data: bytes) -> tuple[str, Optional[int], list[str]]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = reader.pages
    texts = []
    for page in pages:
        try:
            texts.append(page.extract_text() or "")
        except Exception:
            texts.append("")
    text = "\n".join(texts).strip()
    warnings = []
    if not text:
        warnings.append("no extractable text (scanned/image-only PDF?)")
    return text, len(pages), warnings


def _extract_docx(data: bytes) -> tuple[str, Optional[int], list[str]]:
    import docx

    document = docx.Document(io.BytesIO(data))
    text = "\n".join(p.text for p in document.paragraphs).strip()
    return text, None, ([] if text else ["no text in docx"])


def _extract_pptx(data: bytes) -> tuple[str, Optional[int], list[str]]:
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    parts = []
    slide_count = 0
    for slide in prs.slides:
        slide_count += 1
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
    text = "\n".join(parts).strip()
    return text, slide_count, ([] if text else ["no text in pptx"])


def _extract_text(data: bytes) -> tuple[str, Optional[int], list[str]]:
    text = data.decode("utf-8", errors="replace").strip()
    return text, None, ([] if text else ["empty file"])


def extract_text(filename: str, data: bytes) -> tuple[str, Optional[int], list[str]]:
    """Return (text, page_count, warnings). Never raises for parse failures;
    raises UnsupportedDocument only for unknown file types."""
    kind = detect_kind(filename)
    try:
        if kind == "pdf":
            return _extract_pdf(data)
        if kind == "docx":
            return _extract_docx(data)
        if kind == "pptx":
            return _extract_pptx(data)
        return _extract_text(data)  # markdown / text
    except ImportError as exc:
        logger.warning("Parser library missing for %s: %s", kind, exc)
        return "", None, [f"parser library for {kind} not installed"]
    except Exception as exc:
        logger.warning("Failed to parse %s: %s", filename, exc, exc_info=True)
        return "", None, [f"failed to parse {kind}: {exc}"]


# --------------------------------------------------------------------------
# Chunking (token-based, with overlap; whitespace heuristic for tokens)
# --------------------------------------------------------------------------

def chunk_text(text: str, chunk_tokens: int = CHUNK_TOKENS,
               overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping word-window chunks. Empty chunks dropped.

    Words approximate tokens; good enough for retrieval granularity without a
    hard tokenizer dependency.
    """
    words = text.split()
    if not words:
        return []
    chunk_tokens = max(1, chunk_tokens)
    overlap = max(0, min(overlap, chunk_tokens - 1))
    step = chunk_tokens - overlap

    chunks = []
    for start in range(0, len(words), step):
        window = words[start:start + chunk_tokens]
        piece = " ".join(window).strip()
        if piece:
            chunks.append(piece)
        if start + chunk_tokens >= len(words):
            break
    return chunks
