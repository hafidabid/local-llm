from app import db


def _upload(client, name, content, mime="text/markdown"):
    return client.post("/api/documents", files={"file": (name, content, mime)})


# ---- document endpoints --------------------------------------------------

def test_upload_and_list_and_get(client):
    r = _upload(client, "notes.md", b"Pelicans are large water birds with a pouch.")
    assert r.status_code == 200
    doc = r.json()
    assert doc["status"] == "ready" and doc["chunk_count"] >= 1

    lst = client.get("/api/documents").json()
    assert any(d["id"] == doc["id"] for d in lst)

    got = client.get(f"/api/documents/{doc['id']}").json()
    assert got["filename"] == "notes.md"


def test_upload_unsupported_type_415(client):
    r = _upload(client, "x.exe", b"MZ...", mime="application/octet-stream")
    assert r.status_code == 415


def test_get_unknown_document_404(client):
    assert client.get("/api/documents/nope").status_code == 404


def test_delete_document(client):
    doc = _upload(client, "d.md", b"some content about turtles").json()
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 200
    assert client.get(f"/api/documents/{doc['id']}").status_code == 404


def test_delete_unknown_404(client):
    assert client.delete("/api/documents/nope").status_code == 404


def test_upload_empty_marked_failed(client):
    r = _upload(client, "empty.md", b"   ")
    assert r.status_code == 200
    assert r.json()["status"] == "failed"
    assert r.json()["warnings"]


# ---- search endpoint -----------------------------------------------------

def test_search_documents_keyword(client):
    _upload(client, "a.md", b"The quick brown fox jumps over the lazy dog.")
    _upload(client, "b.md", b"Pelicans dive for fish in coastal waters.")
    r = client.post("/api/search", json={"query": "pelicans fish", "sources": ["documents"]})
    assert r.status_code == 200
    body = r.json()
    assert body["used_web"] is False
    assert any("Pelican" in (res["snippet"] or "") for res in body["results"])


def test_search_empty_query(client):
    r = client.post("/api/search", json={"query": "   ", "sources": ["documents"]})
    assert r.status_code == 200
    assert r.json()["results"] == []


def test_search_empty_corpus(client):
    r = client.post("/api/search", json={"query": "anything", "sources": ["documents"]})
    assert r.status_code == 200
    assert r.json()["results"] == []


def test_search_web_offline_degrades(client):
    # force offline via settings so no network probe is attempted
    client.put("/api/settings", json={"connectivity_mode": "offline"})
    r = client.post("/api/search", json={"query": "news", "sources": ["web"]})
    assert r.status_code == 200
    body = r.json()
    assert body["used_web"] is False
    assert any("offline" in w.lower() for w in body["warnings"])


# ---- RAG chat ------------------------------------------------------------

def test_rag_chat_returns_citations(client):
    _upload(client, "kb.md", b"Project Zephyr launches in March. The lead is Dr. Quill.")
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "When does Zephyr launch?"}],
        "use_rag": True,
    })
    assert r.status_code == 200
    citations = r.json()["citations"]
    assert citations and citations[0]["filename"] == "kb.md"


def test_rag_chat_no_match_no_citations(client):
    _upload(client, "kb.md", b"Unrelated content about gardening tools.")
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "quantum chromodynamics lagrangian"}],
        "use_rag": True,
    })
    assert r.status_code == 200
    # no keyword overlap -> no citations, still answers
    assert r.json()["citations"] == []
    assert r.json()["text"] == "stubbed reply"


def test_ws_chat_rag_citations(client, monkeypatch):
    from app import controllers

    def fake_stream(messages, max_tokens, temperature, model_ref=None):
        from app.helpers import resolve_chat_model
        resolve_chat_model(model_ref)
        yield "answer"

    monkeypatch.setattr(controllers, "stream_text", fake_stream)
    _upload(client, "kb.md", b"Project Zephyr launches in March.")

    with client.websocket_connect("/ws/chat") as ws:
        ws.send_json({
            "messages": [{"role": "user", "content": "Zephyr launch"}],
            "use_rag": True,
        })
        while True:
            msg = ws.receive_json()
            if msg["type"] == "done":
                break
        assert "usage" in msg
        assert msg["citations"] and msg["citations"][0]["filename"] == "kb.md"


def test_rag_disabled_no_citations(client):
    _upload(client, "kb.md", b"Project Zephyr launches in March.")
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "Zephyr"}],
        "use_rag": False,
    })
    assert r.json()["citations"] == []
