def test_conversation_crud_flow(client):
    # empty
    assert client.get("/api/conversations").json() == []

    # create
    r = client.post("/api/conversations", json={"title": "first", "model_id": "local-mlx"})
    assert r.status_code == 200
    cid = r.json()["id"]

    # list reflects creation
    lst = client.get("/api/conversations").json()
    assert any(c["id"] == cid for c in lst)

    # get with messages
    detail = client.get(f"/api/conversations/{cid}").json()
    assert detail["title"] == "first" and detail["messages"] == []

    # rename
    r = client.patch(f"/api/conversations/{cid}", json={"title": "renamed"})
    assert r.status_code == 200 and r.json()["title"] == "renamed"

    # delete then 404
    assert client.delete(f"/api/conversations/{cid}").status_code == 200
    assert client.get(f"/api/conversations/{cid}").status_code == 404


def test_get_unknown_conversation_404(client):
    assert client.get("/api/conversations/nope").status_code == 404


def test_rename_unknown_404(client):
    assert client.patch("/api/conversations/nope", json={"title": "x"}).status_code == 404


def test_delete_unknown_404(client):
    assert client.delete("/api/conversations/nope").status_code == 404


def test_rename_empty_title_422(client):
    r = client.post("/api/conversations", json={"title": "t"})
    cid = r.json()["id"]
    assert client.patch(f"/api/conversations/{cid}", json={"title": ""}).status_code == 422


# ---- settings endpoints --------------------------------------------------

def test_settings_get_empty(client):
    assert client.get("/api/settings").json() == {}


def test_settings_put_insert_overwrite_partial(client):
    client.put("/api/settings", json={"connectivity_mode": "auto", "rag_enabled": False})
    client.put("/api/settings", json={"rag_enabled": True})
    s = client.get("/api/settings").json()
    assert s["connectivity_mode"] == "auto" and s["rag_enabled"] is True


def test_settings_put_empty_noop(client):
    r = client.put("/api/settings", json={})
    assert r.status_code == 200 and r.json() == {}


def test_settings_put_non_object_422(client):
    r = client.put("/api/settings", json=["not", "an", "object"])
    assert r.status_code == 422


# ---- message persistence during chat ------------------------------------

def test_chat_with_conversation_persists_exchange(client):
    cid = client.post("/api/conversations", json={"title": "c"}).json()["id"]
    r = client.post("/api/chat", json={
        "conversation_id": cid,
        "messages": [{"role": "user", "content": "hello there"}],
    })
    assert r.status_code == 200
    msgs = client.get(f"/api/conversations/{cid}").json()["messages"]
    roles = [m["role"] for m in msgs]
    assert roles == ["user", "assistant"]
    assert msgs[0]["content"] == "hello there"
    assert msgs[1]["content"] == "stubbed reply"


def test_chat_without_conversation_persists_nothing(client):
    r = client.post("/api/chat", json={
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert r.status_code == 200
    # no conversations created
    assert client.get("/api/conversations").json() == []


def test_chat_unknown_conversation_persists_nothing(client):
    r = client.post("/api/chat", json={
        "conversation_id": "ghost",
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert r.status_code == 200
    assert client.get("/api/conversations").json() == []
