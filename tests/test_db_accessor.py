import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import db


EXPECTED_TABLES = {
    "conversations", "messages", "documents",
    "document_chunks", "settings", "metrics_samples",
}


def _tables():
    rows = db.get_connection().execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    return {r["name"] for r in rows}


def test_init_db_creates_all_tables(temp_db):
    assert EXPECTED_TABLES.issubset(_tables())


def test_init_db_idempotent_preserves_data(temp_db):
    c = db.create_conversation(title="keep")
    db.init_db()
    db.init_db()
    assert db.get_conversation(c["id"]) is not None
    assert EXPECTED_TABLES.issubset(_tables())


# ---- conversations & messages -------------------------------------------

def test_create_and_get_conversation(temp_db):
    c = db.create_conversation(title="hello", model_id="local-mlx")
    got = db.get_conversation(c["id"])
    assert got["title"] == "hello"
    assert got["model_id"] == "local-mlx"
    assert got["messages"] == []


def test_list_empty_then_recency_order(temp_db):
    assert db.list_conversations() == []
    a = db.create_conversation(title="a")
    b = db.create_conversation(title="b")
    db.add_message(a["id"], "user", "ping")  # bumps a's updated_at
    ids = [c["id"] for c in db.list_conversations()]
    assert ids[0] == a["id"] and b["id"] in ids


def test_get_missing_conversation_none(temp_db):
    assert db.get_conversation("nope") is None


def test_rename_conversation(temp_db):
    c = db.create_conversation(title="old")
    out = db.rename_conversation(c["id"], "new")
    assert out["title"] == "new"


def test_rename_missing_none(temp_db):
    assert db.rename_conversation("nope", "x") is None


def test_delete_cascades_messages(temp_db):
    c = db.create_conversation()
    db.add_message(c["id"], "user", "hi")
    assert db.delete_conversation(c["id"]) is True
    # messages gone with the conversation
    remaining = db.get_connection().execute(
        "SELECT COUNT(*) AS n FROM messages WHERE conversation_id = ?", (c["id"],)
    ).fetchone()["n"]
    assert remaining == 0


def test_delete_missing_false(temp_db):
    assert db.delete_conversation("nope") is False


def test_add_message_to_missing_conversation_none(temp_db):
    assert db.add_message("nope", "user", "hi") is None
    # no phantom rows
    n = db.get_connection().execute("SELECT COUNT(*) AS n FROM messages").fetchone()["n"]
    assert n == 0


def test_add_message_bumps_updated_at(temp_db):
    c = db.create_conversation()
    before = db.get_conversation(c["id"])["updated_at"]
    db.add_message(c["id"], "user", "hi", token_count=3, metadata={"k": "v"})
    after = db.get_conversation(c["id"])
    assert after["updated_at"] >= before
    assert after["messages"][0]["metadata"] == {"k": "v"}
    assert after["messages"][0]["token_count"] == 3


def test_message_ordering(temp_db):
    c = db.create_conversation()
    for i in range(20):
        db.add_message(c["id"], "user", f"m{i}")
    contents = [m["content"] for m in db.get_conversation(c["id"])["messages"]]
    assert contents == [f"m{i}" for i in range(20)]


# ---- settings ------------------------------------------------------------

def test_settings_empty_then_upsert(temp_db):
    assert db.get_all_settings() == {}
    db.set_settings({"connectivity_mode": "auto", "rag_enabled": True})
    s = db.get_all_settings()
    assert s["connectivity_mode"] == "auto" and s["rag_enabled"] is True


def test_settings_partial_update_preserves_keys(temp_db):
    db.set_settings({"a": 1, "b": 2})
    db.set_settings({"b": 3})
    s = db.get_all_settings()
    assert s == {"a": 1, "b": 3}


def test_settings_nested_unicode_roundtrip(temp_db):
    val = {"servers": ["x"], "label": "café 😀", "n": 3.5}
    db.set_settings({"mcp_servers": val})
    assert db.get_all_settings()["mcp_servers"] == val


def test_get_setting_default(temp_db):
    assert db.get_setting("missing", default="d") == "d"


# ---- edge / durability ---------------------------------------------------

def test_unicode_content_roundtrip(temp_db):
    c = db.create_conversation(title="日本語 😀")
    db.add_message(c["id"], "user", "emoji 🚀 and ünïcode")
    got = db.get_conversation(c["id"])
    assert got["title"] == "日本語 😀"
    assert got["messages"][0]["content"] == "emoji 🚀 and ünïcode"


def test_long_content_roundtrip(temp_db):
    big = "x" * 50000
    c = db.create_conversation()
    db.add_message(c["id"], "user", big)
    assert db.get_conversation(c["id"])["messages"][0]["content"] == big


def test_sql_injection_shaped_input_is_data(temp_db):
    evil = "Robert'); DROP TABLE conversations;--"
    c = db.create_conversation(title=evil)
    assert db.get_conversation(c["id"])["title"] == evil
    assert "conversations" in _tables()  # table survived


def test_concurrent_writes_no_lost_updates(temp_db):
    c = db.create_conversation()

    def worker(i):
        db.add_message(c["id"], "user", f"msg-{i}")

    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(worker, range(100)))

    n = db.get_connection().execute(
        "SELECT COUNT(*) AS n FROM messages WHERE conversation_id = ?", (c["id"],)
    ).fetchone()["n"]
    assert n == 100


def test_durability_after_reopen(temp_db, tmp_path):
    from app import config

    c = db.create_conversation(title="persist")
    db.set_settings({"k": "v"})
    db.reset_connection()  # close shared connection

    # reopen a brand new raw connection against the same file
    raw = sqlite3.connect(str(config.DB_PATH))
    raw.row_factory = sqlite3.Row
    row = raw.execute("SELECT title FROM conversations WHERE id = ?", (c["id"],)).fetchone()
    setting = raw.execute("SELECT value FROM settings WHERE key = 'k'").fetchone()
    raw.close()
    assert row["title"] == "persist"
    assert setting["value"] == '"v"'
