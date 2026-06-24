"""Minimal SQLite persistence layer.

One file (`config.DB_PATH`), a single shared connection opened with
`check_same_thread=False`, and a module-level lock guarding writes. No ORM,
no migration framework — the whole schema is bootstrapped idempotently by
`init_db()`. `config.DB_PATH` is read dynamically so tests can repoint it.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from app import config


_conn: Optional[sqlite3.Connection] = None
_lock = threading.RLock()


# --------------------------------------------------------------------------
# Connection & schema
# --------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id          TEXT PRIMARY KEY,
    title       TEXT,
    model_id    TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id              TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL,
    content         TEXT NOT NULL,
    token_count     INTEGER,
    created_at      TEXT NOT NULL,
    metadata        TEXT
);
CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS documents (
    id          TEXT PRIMARY KEY,
    filename    TEXT NOT NULL,
    mime_type   TEXT,
    byte_size   INTEGER,
    status      TEXT,
    page_count  INTEGER,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id          TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ordinal     INTEGER NOT NULL,
    text        TEXT NOT NULL,
    token_count INTEGER
);
CREATE INDEX IF NOT EXISTS idx_chunks_document
    ON document_chunks(document_id, ordinal);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS metrics_samples (
    id            TEXT PRIMARY KEY,
    ts            TEXT NOT NULL,
    cpu_pct       REAL,
    ram_used      INTEGER,
    ram_total     INTEGER,
    gpu_active_mem INTEGER,
    gpu_peak_mem   INTEGER
);
CREATE INDEX IF NOT EXISTS idx_metrics_ts ON metrics_samples(ts);
"""


def get_connection() -> sqlite3.Connection:
    """Return the shared connection, opening it against config.DB_PATH once."""
    global _conn
    with _lock:
        if _conn is None:
            config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
            _conn = sqlite3.connect(str(config.DB_PATH), check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA journal_mode=WAL")
            _conn.execute("PRAGMA foreign_keys=ON")
        return _conn


# FTS5 keyword index over chunk text (created best-effort; guarded so a build
# without FTS5 still works via the LIKE fallback).
FTS5_SCHEMA = (
    "CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5("
    "chunk_id UNINDEXED, document_id UNINDEXED, text)"
)

FTS5_ENABLED = False


def init_db() -> None:
    """Create the data dir and all tables idempotently."""
    global FTS5_ENABLED
    conn = get_connection()
    with _lock:
        conn.executescript(SCHEMA)
        conn.commit()
        try:
            conn.execute(FTS5_SCHEMA)
            conn.commit()
            FTS5_ENABLED = True
        except sqlite3.OperationalError:
            FTS5_ENABLED = False


def reset_connection() -> None:
    """Close the shared connection (used by tests to repoint DB_PATH)."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex


def _dumps(value) -> Optional[str]:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False)


def _loads(value: Optional[str]):
    if value is None:
        return None
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return None


# --------------------------------------------------------------------------
# Conversations & messages
# --------------------------------------------------------------------------

def create_conversation(title: Optional[str] = None, model_id: Optional[str] = None) -> dict:
    conn = get_connection()
    cid = _new_id()
    ts = _now()
    with _lock:
        conn.execute(
            "INSERT INTO conversations (id, title, model_id, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (cid, title, model_id, ts, ts),
        )
        conn.commit()
    return {
        "id": cid, "title": title, "model_id": model_id,
        "created_at": ts, "updated_at": ts,
    }


def list_conversations() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, title, model_id, created_at, updated_at"
        " FROM conversations ORDER BY updated_at DESC, created_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_conversation(conversation_id: str) -> Optional[dict]:
    conn = get_connection()
    row = conn.execute(
        "SELECT id, title, model_id, created_at, updated_at"
        " FROM conversations WHERE id = ?",
        (conversation_id,),
    ).fetchone()
    if row is None:
        return None
    convo = dict(row)
    msgs = conn.execute(
        "SELECT id, conversation_id, role, content, token_count, created_at, metadata"
        " FROM messages WHERE conversation_id = ? ORDER BY created_at ASC, rowid ASC",
        (conversation_id,),
    ).fetchall()
    convo["messages"] = [
        {**dict(m), "metadata": _loads(m["metadata"])} for m in msgs
    ]
    return convo


def rename_conversation(conversation_id: str, title: str) -> Optional[dict]:
    conn = get_connection()
    ts = _now()
    with _lock:
        cur = conn.execute(
            "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
            (title, ts, conversation_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return None
    return get_conversation(conversation_id)


def delete_conversation(conversation_id: str) -> bool:
    conn = get_connection()
    with _lock:
        cur = conn.execute(
            "DELETE FROM conversations WHERE id = ?", (conversation_id,)
        )
        conn.commit()
        return cur.rowcount > 0


def add_message(
    conversation_id: str,
    role: str,
    content: str,
    token_count: Optional[int] = None,
    metadata: Optional[dict] = None,
) -> Optional[dict]:
    """Append a message. Returns None if the conversation does not exist."""
    conn = get_connection()
    mid = _new_id()
    ts = _now()
    with _lock:
        exists = conn.execute(
            "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
        ).fetchone()
        if exists is None:
            return None
        conn.execute(
            "INSERT INTO messages"
            " (id, conversation_id, role, content, token_count, created_at, metadata)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (mid, conversation_id, role, content, token_count, ts, _dumps(metadata)),
        )
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (ts, conversation_id),
        )
        conn.commit()
    return {
        "id": mid, "conversation_id": conversation_id, "role": role,
        "content": content, "token_count": token_count,
        "created_at": ts, "metadata": metadata,
    }


# --------------------------------------------------------------------------
# Settings (untyped key/value store)
# --------------------------------------------------------------------------

def get_all_settings() -> dict:
    conn = get_connection()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r["key"]: _loads(r["value"]) for r in rows}


def get_setting(key: str, default=None):
    conn = get_connection()
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?", (key,)
    ).fetchone()
    if row is None:
        return default
    return _loads(row["value"])


# --------------------------------------------------------------------------
# Documents & chunks
# --------------------------------------------------------------------------

def add_document(filename: str, mime_type: Optional[str], byte_size: int,
                 status: str = "pending", page_count: Optional[int] = None) -> dict:
    conn = get_connection()
    did = _new_id()
    ts = _now()
    with _lock:
        conn.execute(
            "INSERT INTO documents"
            " (id, filename, mime_type, byte_size, status, page_count, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (did, filename, mime_type, byte_size, status, page_count, ts),
        )
        conn.commit()
    return {
        "id": did, "filename": filename, "mime_type": mime_type,
        "byte_size": byte_size, "status": status, "page_count": page_count,
        "created_at": ts,
    }


def update_document_status(document_id: str, status: str,
                           page_count: Optional[int] = None) -> None:
    conn = get_connection()
    with _lock:
        if page_count is None:
            conn.execute("UPDATE documents SET status = ? WHERE id = ?",
                         (status, document_id))
        else:
            conn.execute("UPDATE documents SET status = ?, page_count = ? WHERE id = ?",
                         (status, page_count, document_id))
        conn.commit()


def list_documents() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT d.*, (SELECT COUNT(*) FROM document_chunks c WHERE c.document_id = d.id)"
        " AS chunk_count FROM documents d ORDER BY created_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_document(document_id: str) -> Optional[dict]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if row is None:
        return None
    doc = dict(row)
    doc["chunk_count"] = conn.execute(
        "SELECT COUNT(*) AS n FROM document_chunks WHERE document_id = ?", (document_id,)
    ).fetchone()["n"]
    return doc


def delete_document(document_id: str) -> bool:
    conn = get_connection()
    with _lock:
        cur = conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        if FTS5_ENABLED:
            conn.execute("DELETE FROM chunks_fts WHERE document_id = ?", (document_id,))
        conn.commit()
        return cur.rowcount > 0


def add_chunks(document_id: str, chunks: list[str],
               token_counts: Optional[list[int]] = None) -> list[str]:
    """Insert chunk rows (+ FTS index) for a document. Returns chunk ids."""
    conn = get_connection()
    ids: list[str] = []
    with _lock:
        for ordinal, text in enumerate(chunks):
            cid = _new_id()
            ids.append(cid)
            tc = token_counts[ordinal] if token_counts else None
            conn.execute(
                "INSERT INTO document_chunks (id, document_id, ordinal, text, token_count)"
                " VALUES (?, ?, ?, ?, ?)",
                (cid, document_id, ordinal, text, tc),
            )
            if FTS5_ENABLED:
                conn.execute(
                    "INSERT INTO chunks_fts (chunk_id, document_id, text) VALUES (?, ?, ?)",
                    (cid, document_id, text),
                )
        conn.commit()
    return ids


def _fts_query(query: str) -> str:
    """Build a safe FTS5 MATCH expression from arbitrary text (quoted OR-terms)."""
    import re

    terms = re.findall(r"\w+", query)
    if not terms:
        return '""'
    return " OR ".join(f'"{t}"' for t in terms)


def search_chunks_keyword(query: str, top_k: int = 5,
                          document_ids: Optional[list[str]] = None) -> list[dict]:
    """Keyword search over chunks. Uses FTS5/BM25 when available, else LIKE."""
    conn = get_connection()
    results: list[dict] = []
    if FTS5_ENABLED:
        sql = (
            "SELECT f.chunk_id, f.document_id, c.ordinal, c.text,"
            " bm25(chunks_fts) AS score, d.filename"
            " FROM chunks_fts f"
            " JOIN document_chunks c ON c.id = f.chunk_id"
            " JOIN documents d ON d.id = f.document_id"
            " WHERE chunks_fts MATCH ?"
        )
        params: list = [_fts_query(query)]
        if document_ids:
            placeholders = ",".join("?" * len(document_ids))
            sql += f" AND f.document_id IN ({placeholders})"
            params.extend(document_ids)
        sql += " ORDER BY score LIMIT ?"
        params.append(top_k)
        try:
            rows = conn.execute(sql, params).fetchall()
            for r in rows:
                d = dict(r)
                d["score"] = -float(d["score"])  # bm25: lower is better -> invert
                results.append(d)
            return results
        except sqlite3.OperationalError:
            pass  # fall through to LIKE

    # LIKE fallback
    like = f"%{query}%"
    sql = (
        "SELECT c.id AS chunk_id, c.document_id, c.ordinal, c.text, d.filename"
        " FROM document_chunks c JOIN documents d ON d.id = c.document_id"
        " WHERE c.text LIKE ?"
    )
    params = [like]
    if document_ids:
        placeholders = ",".join("?" * len(document_ids))
        sql += f" AND c.document_id IN ({placeholders})"
        params.extend(document_ids)
    sql += " LIMIT ?"
    params.append(top_k)
    rows = conn.execute(sql, params).fetchall()
    for r in rows:
        d = dict(r)
        d["score"] = 1.0
        results.append(d)
    return results


def all_chunks() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT c.id AS chunk_id, c.document_id, c.ordinal, c.text, d.filename"
        " FROM document_chunks c JOIN documents d ON d.id = c.document_id"
    ).fetchall()
    return [dict(r) for r in rows]


def add_metrics_sample(snapshot: dict) -> None:
    """Persist a metrics snapshot (best-effort; called by telemetry)."""
    conn = get_connection()
    gpu = snapshot.get("gpu") or {}
    ram = snapshot.get("ram") or {}
    with _lock:
        conn.execute(
            "INSERT INTO metrics_samples"
            " (id, ts, cpu_pct, ram_used, ram_total, gpu_active_mem, gpu_peak_mem)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                _new_id(),
                _now(),
                snapshot.get("cpu_pct"),
                ram.get("used"),
                ram.get("total"),
                gpu.get("active_mem"),
                gpu.get("peak_mem"),
            ),
        )
        conn.commit()


def set_settings(mapping: dict) -> dict:
    conn = get_connection()
    with _lock:
        for key, value in mapping.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, _dumps(value)),
            )
        conn.commit()
    return get_all_settings()
