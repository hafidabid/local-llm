"""Retrieval-augmented generation: retrieve chunks, inject a numbered context
block, and produce structured citations.
"""
from __future__ import annotations

from typing import Optional

from app import search
from app.models import ChatMessage

RAG_TOP_K = 5
CONTEXT_CHAR_BUDGET = 6000


def retrieve(query: str, top_k: int = RAG_TOP_K,
             document_ids: Optional[list[str]] = None) -> list[dict]:
    return search.search_documents(query, top_k=top_k, document_ids=document_ids)


def build_context_block(results: list[dict]) -> str:
    """Numbered sources block instructing the model to cite [n]."""
    lines = [
        "You have access to the following retrieved document excerpts. "
        "Use them to answer and cite sources as [n] where relevant.\n"
    ]
    used = 0
    for i, r in enumerate(results, start=1):
        snippet = r.get("snippet") or ""
        entry = f"[{i}] {r.get('title')} (chunk {r.get('chunk_ordinal')}): {snippet}"
        if used + len(entry) > CONTEXT_CHAR_BUDGET:
            break
        lines.append(entry)
        used += len(entry)
    return "\n".join(lines)


def citations_from_results(results: list[dict]) -> list[dict]:
    citations = []
    for i, r in enumerate(results, start=1):
        citations.append({
            "index": i,
            "document_id": r.get("document_id"),
            "filename": r.get("title"),
            "chunk_ordinal": r.get("chunk_ordinal"),
            "snippet": r.get("snippet"),
            "score": r.get("score"),
        })
    return citations


def augment_messages(
    messages: list[ChatMessage],
    *,
    top_k: int = RAG_TOP_K,
    document_ids: Optional[list[str]] = None,
) -> tuple[list[ChatMessage], list[dict]]:
    """Return (augmented_messages, citations).

    When no chunks match, returns the original messages and empty citations so
    the model answers without context.
    """
    query = ""
    for m in reversed(messages):
        if m.role == "user":
            query = m.content
            break
    if not query:
        return messages, []

    results = retrieve(query, top_k=top_k, document_ids=document_ids)
    if not results:
        return messages, []

    context = ChatMessage(role="system", content=build_context_block(results))
    return [context, *messages], citations_from_results(results)
