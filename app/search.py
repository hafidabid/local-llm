"""Search orchestration: local document search (keyword + optional embedding
re-rank), connectivity-mode probing, online web search (DuckDuckGo default),
and an MCP client tool listing. Everything degrades gracefully with warnings.
"""
from __future__ import annotations

from typing import Optional

from app import db
from app import embeddings
from app.helpers import logger
from app.model_manager import is_online


# --------------------------------------------------------------------------
# Connectivity mode
# --------------------------------------------------------------------------

def connectivity_mode() -> str:
    try:
        return db.get_setting("connectivity_mode", "auto") or "auto"
    except Exception:
        return "auto"


def effective_online() -> bool:
    """Resolve the effective online state from settings + a probe."""
    mode = connectivity_mode()
    if mode == "offline":
        return False
    if mode == "online":
        return True
    # auto -> probe
    return is_online()


# --------------------------------------------------------------------------
# Local document search
# --------------------------------------------------------------------------

def _citation(filename: str, ordinal) -> str:
    return f"{filename} (chunk {ordinal})"


def search_documents(query: str, top_k: int = 5,
                     document_ids: Optional[list[str]] = None) -> list[dict]:
    """Keyword retrieval, optionally re-ranked by local embeddings."""
    # gather a candidate pool a bit larger than top_k for re-ranking
    pool = db.search_chunks_keyword(query, top_k=max(top_k * 4, top_k), document_ids=document_ids)
    if not pool:
        return []

    qvec = embeddings.embed_texts([query])
    if qvec:
        cvecs = embeddings.embed_texts([c["text"] for c in pool])
        if cvecs:
            for c, cv in zip(pool, cvecs):
                c["score"] = embeddings.cosine(qvec[0], cv)
            pool.sort(key=lambda c: c["score"], reverse=True)

    out = []
    for c in pool[:top_k]:
        snippet = (c["text"][:280] + "…") if len(c["text"]) > 280 else c["text"]
        out.append({
            "source": "documents",
            "title": c.get("filename"),
            "snippet": snippet,
            "score": round(float(c["score"]), 4),
            "citation": _citation(c.get("filename"), c.get("ordinal")),
            "document_id": c.get("document_id"),
            "chunk_ordinal": c.get("ordinal"),
        })
    return out


# --------------------------------------------------------------------------
# Web search (online-only, pluggable, default DuckDuckGo)
# --------------------------------------------------------------------------

class WebSearchUnavailable(Exception):
    pass


def _provider() -> str:
    try:
        return db.get_setting("search_provider", "duckduckgo") or "duckduckgo"
    except Exception:
        return "duckduckgo"


def web_search(query: str, top_k: int = 5) -> list[dict]:
    """Run a web search via the configured provider. Raises
    WebSearchUnavailable when the provider/library/network is unavailable."""
    provider = _provider()
    try:
        if provider == "duckduckgo":
            from duckduckgo_search import DDGS

            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=top_k):
                    results.append({
                        "source": "web",
                        "title": r.get("title"),
                        "snippet": r.get("body"),
                        "score": None,
                        "citation": r.get("href"),
                    })
            return results
        raise WebSearchUnavailable(f"provider {provider!r} not implemented")
    except WebSearchUnavailable:
        raise
    except ImportError as exc:
        raise WebSearchUnavailable(f"web search library missing: {exc}")
    except Exception as exc:
        raise WebSearchUnavailable(f"web search failed: {exc}")


# --------------------------------------------------------------------------
# Combined search
# --------------------------------------------------------------------------

def run_search(query: str, sources: list[str], top_k: int = 5,
               document_ids: Optional[list[str]] = None) -> dict:
    warnings: list[str] = []
    results: list[dict] = []
    used_web = False

    if not query or not query.strip():
        return {"results": [], "used_web": False, "warnings": ["empty query"]}

    if "documents" in sources:
        results.extend(search_documents(query, top_k=top_k, document_ids=document_ids))
        if not db.FTS5_ENABLED:
            warnings.append("FTS5 unavailable; used LIKE keyword fallback")
        elif not embeddings.embeddings_available():
            warnings.append("embedding model unavailable; used keyword search")

    if "web" in sources:
        if not effective_online():
            warnings.append("offline: web search skipped")
        else:
            try:
                results.extend(web_search(query, top_k=top_k))
                used_web = True
            except WebSearchUnavailable as exc:
                warnings.append(str(exc))

    return {"results": results, "used_web": used_web, "warnings": warnings}


# --------------------------------------------------------------------------
# MCP client (online-only, best-effort)
# --------------------------------------------------------------------------

def list_mcp_tools() -> dict:
    """List tools exposed by configured MCP servers. Degrades with warnings."""
    warnings: list[str] = []
    if not effective_online():
        return {"tools": [], "warnings": ["offline: MCP disabled"]}
    try:
        servers = db.get_setting("mcp_servers", []) or []
    except Exception:
        servers = []
    if not servers:
        return {"tools": [], "warnings": ["no MCP servers configured"]}
    try:
        import mcp  # noqa: F401
    except Exception:
        return {"tools": [], "warnings": ["MCP client library not installed"]}
    # Actual connection is performed lazily per server; we surface config here.
    tools: list[dict] = []
    for s in servers:
        name = s.get("name") if isinstance(s, dict) else str(s)
        warnings.append(f"MCP server {name!r} configured (connection on demand)")
    return {"tools": tools, "warnings": warnings}
