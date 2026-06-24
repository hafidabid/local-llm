"""Optional local embeddings. Fully degradable: when no embedding backend is
available, `embed_texts` returns None and callers fall back to keyword search.
"""
from __future__ import annotations

import math
from typing import Optional

from app.helpers import logger

_AVAILABLE: Optional[bool] = None


def embeddings_available() -> bool:
    global _AVAILABLE
    if _AVAILABLE is None:
        try:
            import sentence_transformers  # noqa: F401
            _AVAILABLE = True
        except Exception:
            _AVAILABLE = False
    return _AVAILABLE


_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    return _model


def embed_texts(texts: list[str]) -> Optional[list[list[float]]]:
    """Return L2-normalized embeddings, or None if no backend is available."""
    if not texts or not embeddings_available():
        return None
    try:
        model = _get_model()
        vectors = model.encode(list(texts), normalize_embeddings=True)
        return [list(map(float, v)) for v in vectors]
    except Exception:
        logger.warning("embedding failed; falling back to keyword search", exc_info=True)
        return None


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)
